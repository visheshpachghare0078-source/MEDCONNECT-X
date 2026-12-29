"""Doctor verification and verified-directory use cases."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.ml.doctor_discovery_ranker import DoctorDiscoveryRanker
from app.ml.doctor_relevance_ranker import DoctorRelevanceRanker
from app.ml.doctor_query_understanding import specialty_from_natural_language
from app.models.doctor_verification import DoctorVerification
from app.models.appointment_feedback import AppointmentFeedback
from app.models.profile import Profile
from app.models.user import User
from app.models.doctor_availability import DoctorAvailability
from app.repositories.doctor_verification_repository import DoctorVerificationRepository
from app.repositories.user_repository import UserRepository
from app.schemas.verification import (
    DoctorDirectoryItem,
    DoctorVerificationQueueItem,
    DoctorVerificationResponse,
    VerificationSubmission,
    VerificationDocumentLinkResponse,
)
from app.services.audit_service import AuditService
from app.services.errors import (
    ConflictError,
    InvalidMedicalDocumentError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage
from app.services.profile_photo_storage import ProfilePhotoStorage


_SUPPORTED_VERIFICATION_DOCUMENTS = {
    "application/pdf": (b"%PDF-", ".pdf"),
    "image/jpeg": (b"\xff\xd8\xff", ".jpg"),
    "image/png": (b"\x89PNG\r\n\x1a\n", ".png"),
}


class DoctorVerificationService:
    @classmethod
    def initialize(cls) -> None:
        init_db()

    @classmethod
    def submit(
        cls,
        doctor: User,
        payload: VerificationSubmission,
    ) -> DoctorVerificationResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = DoctorVerificationRepository(session)
            if repository.get_active_for_doctor(doctor.id):
                raise ConflictError("A pending or approved verification already exists.")
            request_id = str(uuid4())
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="doctor_verification.submitted",
                resource_type="doctor_verification",
                resource_id=request_id,
            )
            try:
                request = repository.create(
                    request_id=request_id,
                    doctor_id=doctor.id,
                    specialty=payload.specialty,
                    license_number=payload.license_number,
                    issuing_region=payload.issuing_region,
                )
            except IntegrityError as exc:
                session.rollback()
                raise ConflictError("A pending or approved verification already exists.") from exc
            return cls._response(request)

    @classmethod
    def submit_with_document(
        cls,
        doctor: User,
        payload: VerificationSubmission,
        *,
        content_type: str | None,
        content: bytes,
    ) -> DoctorVerificationResponse:
        """Create a verification request and store its required proof privately."""
        cls.initialize()
        with SessionLocal() as session:
            if DoctorVerificationRepository(session).get_active_for_doctor(doctor.id):
                raise ConflictError("A pending or approved verification already exists.")
        normalized_type, extension = cls._validate_document(content_type, content)
        if not settings.medical_document_storage_configured:
            raise MedicalDocumentStorageError("Private document storage is not configured.")
        cls._scan_document(doctor.id, content)

        request_id = str(uuid4())
        storage_key = f"doctor-verifications/{uuid4().hex}{extension}"

        MedicalDocumentStorage.upload(
            storage_key=storage_key,
            content=content,
            content_type=normalized_type,
        )
        try:
            with SessionLocal() as session:
                repository = DoctorVerificationRepository(session)
                if repository.get_active_for_doctor(doctor.id):
                    raise ConflictError("A pending or approved verification already exists.")
                AuditService.record(
                    session,
                    actor_user_id=doctor.id,
                    action="doctor_verification.submitted",
                    resource_type="doctor_verification",
                    resource_id=request_id,
                )
                request = repository.create(
                    request_id=request_id,
                    doctor_id=doctor.id,
                    specialty=payload.specialty,
                    license_number=payload.license_number,
                    issuing_region=payload.issuing_region,
                    document_storage_key=storage_key,
                )
                return cls._response(request)
        except IntegrityError as exc:
            cls._remove_uploaded_document(storage_key)
            raise ConflictError("A pending or approved verification already exists.") from exc
        except Exception:
            cls._remove_uploaded_document(storage_key)
            raise

    @classmethod
    def attach_document(
        cls,
        doctor: User,
        *,
        content_type: str | None,
        content: bytes,
    ) -> DoctorVerificationResponse:
        """Attach proof to an older pending request that predates document upload."""
        cls.initialize()
        with SessionLocal() as session:
            request = DoctorVerificationRepository(session).get_latest_for_doctor(doctor.id)
            if request is None:
                raise ResourceNotFoundError("No doctor verification request was found.")
            if request.status != "pending":
                raise ConflictError("A document can only be attached to a pending request.")
            if request.document_storage_key:
                raise ConflictError("A verification document has already been uploaded.")

        normalized_type, extension = cls._validate_document(content_type, content)
        if not settings.medical_document_storage_configured:
            raise MedicalDocumentStorageError("Private document storage is not configured.")
        cls._scan_document(doctor.id, content)
        storage_key = f"doctor-verifications/{uuid4().hex}/{uuid4().hex}{extension}"

        MedicalDocumentStorage.upload(
            storage_key=storage_key,
            content=content,
            content_type=normalized_type,
        )
        try:
            with SessionLocal() as session:
                repository = DoctorVerificationRepository(session)
                request = repository.get_latest_for_doctor_for_update(doctor.id)
                if request is None:
                    raise ResourceNotFoundError("No doctor verification request was found.")
                if request.status != "pending":
                    raise ConflictError("A document can only be attached to a pending request.")
                if request.document_storage_key:
                    raise ConflictError("A verification document has already been uploaded.")
                request.document_storage_key = storage_key
                AuditService.record(
                    session,
                    actor_user_id=doctor.id,
                    action="doctor_verification.document_uploaded",
                    resource_type="doctor_verification",
                    resource_id=request.id,
                )
                session.commit()
                session.refresh(request)
                return cls._response(request)
        except Exception:
            cls._remove_uploaded_document(storage_key)
            raise

    @classmethod
    def create_document_link(
        cls, request_id: str, *, admin_id: str
    ) -> VerificationDocumentLinkResponse:
        cls.initialize()
        with SessionLocal() as session:
            request = DoctorVerificationRepository(session).get_by_id(request_id)
            if request is None or not request.document_storage_key:
                raise ResourceNotFoundError("Verification document not found.")
            ttl = settings.medical_document_signed_url_ttl_seconds
            url = MedicalDocumentStorage.create_download_url(
                storage_key=request.document_storage_key,
                expires_in=ttl,
            )
            AuditService.record(
                session,
                actor_user_id=admin_id,
                action="doctor_verification.document_download_link_created",
                resource_type="doctor_verification",
                resource_id=request.id,
            )
            session.commit()
            return VerificationDocumentLinkResponse(
                url=url,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=ttl),
            )

    @classmethod
    def get_mine(cls, doctor_id: str) -> DoctorVerificationResponse:
        cls.initialize()
        with SessionLocal() as session:
            request = DoctorVerificationRepository(session).get_latest_for_doctor(doctor_id)
            if request is None:
                raise ResourceNotFoundError("No doctor verification request was found.")
            response = cls._response(request)
            AuditService.record(
                session,
                actor_user_id=doctor_id,
                action="doctor_verification.viewed",
                resource_type="doctor_verification",
                resource_id=request.id,
            )
            session.commit()
            return response

    @classmethod
    def list_queue(
        cls,
        status_filter: str | None,
        *,
        admin_id: str,
        limit: int = 50,
        after_submitted_at: datetime | None = None,
        after_request_id: str | None = None,
    ) -> list[DoctorVerificationQueueItem]:
        cls.initialize()
        with SessionLocal() as session:
            verification_repository = DoctorVerificationRepository(session)
            user_repository = UserRepository(session)
            items: list[DoctorVerificationQueueItem] = []
            for request in verification_repository.list_requests(
                status_filter,
                limit=limit,
                after_submitted_at=after_submitted_at,
                after_request_id=after_request_id,
            ):
                doctor = user_repository.get_by_id(request.doctor_id)
                if doctor is None:
                    continue
                items.append(
                    DoctorVerificationQueueItem(
                        **cls._response(request).model_dump(),
                        doctor_name=doctor.full_name or "Doctor",
                        doctor_email=doctor.email,
                    )
                )
            AuditService.record(
                session,
                actor_user_id=admin_id,
                action="doctor_verification.queue_read",
                resource_type="doctor_verification_queue",
            )
            session.commit()
            return items

    @classmethod
    def review(
        cls,
        request_id: str,
        *,
        reviewer_id: str,
        decision: str,
        note: str | None,
    ) -> DoctorVerificationResponse:
        cls.initialize()
        with SessionLocal() as session:
            repository = DoctorVerificationRepository(session)
            request = repository.get_by_id(request_id, for_update=True)
            if request is None:
                raise ResourceNotFoundError("Doctor verification request not found.")
            if request.status != "pending":
                raise ConflictError("Only pending verification requests can be reviewed.")
            if decision == "approved" and not request.document_storage_key:
                raise ConflictError(
                    "Upload the doctor’s license verification document before approval."
                )
            AuditService.record(
                session,
                actor_user_id=reviewer_id,
                action=f"doctor_verification.{decision}",
                resource_type="doctor_verification",
                resource_id=request.id,
            )
            request = repository.review(
                request,
                decision=decision,
                reviewer_id=reviewer_id,
                note=note,
            )
            return cls._response(request)

    @classmethod
    def list_verified_doctors(
        cls,
        *,
        query: str | None,
        specialty: str | None,
        region: str | None = None,
        limit: int,
        after_doctor_id: str | None = None,
        available_weekday: int | None = None,
        available_at: str | None = None,
    ) -> list[DoctorDirectoryItem]:
        cls.initialize()
        original_query = query
        interpreted_specialty = specialty_from_natural_language(query) if not specialty else None
        if interpreted_specialty:
            specialty = interpreted_specialty
            query = None

        with SessionLocal() as session:
            statement = (
                session.query(User, DoctorVerification)
                .join(
                    DoctorVerification,
                    DoctorVerification.doctor_id == User.id,
                )
                .filter(
                    User.role == "doctor",
                    DoctorVerification.status == "approved",
                )
            )
            statement = statement.outerjoin(
                Profile,
                (Profile.user_id == User.id) & (Profile.bio_public.is_(True)),
            )
            if specialty:
                statement = statement.filter(
                    DoctorVerification.specialty.ilike(f"%{specialty.strip()}%")
                )
            if region and region.strip():
                statement = statement.filter(
                    DoctorVerification.issuing_region.ilike(f"%{region.strip()}%")
                )
            if available_weekday is not None or available_at is not None:
                statement = statement.join(
                    DoctorAvailability,
                    DoctorAvailability.doctor_id == User.id,
                )
                if available_weekday is not None:
                    statement = statement.filter(DoctorAvailability.weekday == available_weekday)
                if available_at is not None:
                    statement = statement.filter(
                        DoctorAvailability.starts_at <= available_at,
                        DoctorAvailability.ends_at > available_at,
                    )
                statement = statement.distinct()
            feedback = (
                session.query(
                    AppointmentFeedback.doctor_id.label("doctor_id"),
                    func.avg(AppointmentFeedback.rating).label("average_rating"),
                    func.count(AppointmentFeedback.id).label("review_count"),
                )
                .group_by(AppointmentFeedback.doctor_id)
                .subquery()
            )
            statement = statement.outerjoin(feedback, feedback.c.doctor_id == User.id)
            rows = (
                statement.order_by(User.full_name.asc())
                .add_columns(
                    Profile.bio,
                    Profile.photo_storage_key,
                    feedback.c.average_rating,
                    feedback.c.review_count,
                )
                .all()
            )
            photo_keys = {
                doctor.id: photo_storage_key
                for doctor, _, _, photo_storage_key, _, _ in rows
                if photo_storage_key
            }
            doctors = [
                DoctorDirectoryItem(
                    doctor_id=doctor.id,
                    name=doctor.full_name or "Doctor",
                    specialty=verification.specialty,
                    bio=bio,
                    average_rating=float(average_rating) if average_rating is not None else None,
                    review_count=review_count or 0,
                )
                for doctor, verification, bio, photo_storage_key, average_rating, review_count in rows
            ]
            if settings.doctor_discovery_ranking_enabled:
                if interpreted_specialty and original_query:
                    relevance_ranked = DoctorRelevanceRanker.rank(
                        doctors, query=original_query
                    )
                    ranked = DoctorDiscoveryRanker._page(
                        relevance_ranked,
                        limit=limit,
                        after_doctor_id=after_doctor_id,
                    )
                else:
                    ranked = DoctorDiscoveryRanker.rank(
                        doctors,
                        name_query=query,
                        limit=limit,
                        after_doctor_id=after_doctor_id,
                    )
            else:
                normalized_query = (query or "").strip().casefold()
                matching_doctors = (
                    [doctor for doctor in doctors if normalized_query in doctor.name.casefold()]
                    if normalized_query
                    else doctors
                )
                ranked = DoctorDiscoveryRanker.rank(
                    matching_doctors,
                    name_query=None,
                    limit=limit,
                    after_doctor_id=after_doctor_id,
                )
            return [
                doctor.model_copy(
                    update={"photo_url": cls._photo_url(photo_keys[doctor.doctor_id])}
                )
                if doctor.doctor_id in photo_keys
                else doctor
                for doctor in ranked
            ]

    @staticmethod
    def _photo_url(storage_key: str) -> str | None:
        try:
            return ProfilePhotoStorage.create_view_url(storage_key=storage_key)
        except MedicalDocumentStorageError:
            return None

    @staticmethod
    def _response(request) -> DoctorVerificationResponse:
        return DoctorVerificationResponse(
            id=request.id,
            doctor_id=request.doctor_id,
            specialty=request.specialty,
            license_number=request.license_number,
            issuing_region=request.issuing_region,
            has_verification_document=bool(request.document_storage_key),
            status=request.status,
            submitted_at=request.submitted_at,
            reviewed_at=request.reviewed_at,
            reviewer_note=request.reviewer_note,
        )

    @staticmethod
    def _validate_document(content_type: str | None, content: bytes) -> tuple[str, str]:
        normalized_type = (content_type or "").lower().strip()
        supported = _SUPPORTED_VERIFICATION_DOCUMENTS.get(normalized_type)
        if supported is None:
            raise InvalidMedicalDocumentError(
                "Upload a license document as a PDF, JPEG, or PNG file."
            )
        if len(content) > settings.medical_document_max_bytes:
            raise MedicalDocumentTooLargeError("Document exceeds the configured size limit.")
        signature, extension = supported
        if not content.startswith(signature):
            raise InvalidMedicalDocumentError(
                "The file content does not match its declared format."
            )
        return normalized_type, extension

    @staticmethod
    def _scan_document(doctor_id: str, content: bytes) -> None:
        staging_scan_bypassed = (
            settings.environment.lower() == "staging"
            and not settings.medical_document_scan_enabled
        )
        if staging_scan_bypassed:
            return
        try:
            MedicalDocumentScanner.scan(content)
        except MedicalDocumentMalwareDetectedError:
            with SessionLocal() as session:
                AuditService.record(
                    session,
                    actor_user_id=doctor_id,
                    action="doctor_verification.document_rejected_malware",
                    resource_type="doctor_verification_document",
                )
                session.commit()
            raise

    @staticmethod
    def _remove_uploaded_document(storage_key: str) -> None:
        try:
            MedicalDocumentStorage.remove(storage_key=storage_key)
        except MedicalDocumentStorageError:
            # Keep the original submission error. A failed cleanup can be handled
            # from the storage bucket without exposing the object key to clients.
            pass
