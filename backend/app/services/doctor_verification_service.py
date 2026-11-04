"""Doctor verification and verified-directory use cases."""

from __future__ import annotations

from datetime import datetime
from uuid import uuid4

from sqlalchemy import func
from sqlalchemy.exc import IntegrityError

from app.core.config import settings
from app.db.session import SessionLocal, init_db
from app.ml.doctor_discovery_ranker import DoctorDiscoveryRanker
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
)
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, ResourceNotFoundError
from app.services.profile_photo_storage import ProfilePhotoStorage
from app.services.errors import MedicalDocumentStorageError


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
        limit: int,
        after_doctor_id: str | None = None,
        available_weekday: int | None = None,
        available_at: str | None = None,
    ) -> list[DoctorDirectoryItem]:
        cls.initialize()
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
            status=request.status,
            submitted_at=request.submitted_at,
            reviewed_at=request.reviewed_at,
            reviewer_note=request.reviewer_note,
        )
