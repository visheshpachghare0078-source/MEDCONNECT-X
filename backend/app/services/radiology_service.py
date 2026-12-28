"""Business logic for radiology technicians, X-ray screening, and verified reports."""

from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json
from uuid import uuid4

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.ai.radiology_screening import screen_chest_xray, validate_xray_image_bytes
from app.core.security import hash_password
from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.doctor_verification import DoctorVerification
from app.models.radiology import (
    DoctorTechnicianConnection,
    RadiologyCaseAuthorization,
    RadiologyReport,
    RadiologySubmission,
    TechnicianProfile,
)
from app.models.user import User
from app.schemas.radiology import (
    DoctorTechnicianConnectionResponse,
    RadiologyCaseAuthResponse,
    RadiologyOverviewOption,
    RadiologyReportRequest,
    RadiologyReportResponse,
    RadiologyScreeningOutput,
    RadiologySubmissionResponse,
    TechnicianActivationRequest,
    TechnicianCreateRequest,
    TechnicianProfileResponse,
    TechnicianVerificationRequest,
)
from app.services.audit_service import AuditService
from app.services.errors import (
    ConflictError,
    InvalidMedicalDocumentError,
    InvalidXrayImageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)
from app.services.medical_document_scanner import MedicalDocumentScanner
from app.services.medical_document_storage import MedicalDocumentStorage

MAX_XRAY_BYTES = 15 * 1024 * 1024
MAX_CERT_BYTES = 10 * 1024 * 1024
ALLOWED_XRAY_TYPES = {"image/png", "image/jpeg", "image/jpg", "image/webp"}
ALLOWED_CERT_TYPES = {"application/pdf", "image/png", "image/jpeg", "image/jpg"}
DOWNLOAD_URL_TTL_SECONDS = 300


class RadiologyService:
    """Service layer for technician management, X-ray uploads, and radiologist verification."""

    @staticmethod
    def _to_tech_response(user: User, profile: TechnicianProfile) -> TechnicianProfileResponse:
        return TechnicianProfileResponse(
            user_id=user.id,
            email=user.email,
            full_name=user.full_name,
            role=user.role,
            is_active=user.is_active,
            mobile_number=profile.mobile_number,
            qualification=profile.qualification,
            diagnostic_centre=profile.diagnostic_centre,
            certification_document_key=profile.certification_document_key,
            verification_status=profile.verification_status,
            reviewer_note=profile.reviewer_note,
            verified_at=profile.verified_at,
            created_at=profile.created_at,
        )

    @classmethod
    def list_technicians(
        cls, *, verification_status: str | None = None, query: str | None = None
    ) -> list[TechnicianProfileResponse]:
        init_db()
        with SessionLocal() as session:
            stmt = (
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(User.role == "radiology_technician", User.deleted_at.is_(None))
            )
            if verification_status:
                stmt = stmt.where(TechnicianProfile.verification_status == verification_status)
            if query and query.strip():
                like = f"%{query.strip().lower()}%"
                stmt = stmt.where(
                    or_(
                        func.lower(User.full_name).like(like),
                        func.lower(User.email).like(like),
                        func.lower(TechnicianProfile.diagnostic_centre).like(like),
                        func.lower(TechnicianProfile.qualification).like(like),
                    )
                )
            rows = session.execute(stmt.order_by(TechnicianProfile.created_at.desc())).all()
            return [cls._to_tech_response(user, profile) for user, profile in rows]

    @classmethod
    def create_technician(
        cls, *, admin_user: User, payload: TechnicianCreateRequest
    ) -> TechnicianProfileResponse:
        init_db()
        normalized_email = payload.email.strip().lower()
        with SessionLocal() as session:
            existing = session.scalar(select(User).where(User.email == normalized_email))
            if existing is not None:
                raise ConflictError("An account with this email already exists.")

            user = User(
                id=str(uuid4()),
                email=normalized_email,
                full_name=payload.full_name.strip(),
                role="radiology_technician",
                password_hash=hash_password(payload.password),
                is_active=True,
            )
            profile = TechnicianProfile(
                id=str(uuid4()),
                user_id=user.id,
                mobile_number=payload.mobile_number.strip(),
                qualification=payload.qualification.strip(),
                diagnostic_centre=payload.diagnostic_centre.strip(),
                verification_status="pending",
                reviewer_note=payload.reviewer_note.strip() if payload.reviewer_note else None,
            )
            session.add(user)
            session.add(profile)
            AuditService.record(
                session,
                actor_user_id=admin_user.id,
                action="radiology_technician.created",
                resource_type="technician_profile",
                resource_id=profile.id,
            )
            session.commit()
            session.refresh(user)
            session.refresh(profile)
            return cls._to_tech_response(user, profile)

    @classmethod
    def upload_technician_certification(
        cls,
        *,
        admin_user: User,
        technician_user_id: str,
        filename: str,
        content_type: str | None,
        content: bytes,
    ) -> TechnicianProfileResponse:
        init_db()
        normalized_type = (content_type or "application/octet-stream").lower().split(";")[0].strip()
        if normalized_type not in ALLOWED_CERT_TYPES:
            raise InvalidMedicalDocumentError(
                "Certification document must be a PDF, PNG, or JPEG file."
            )
        if not content or len(content) > MAX_CERT_BYTES:
            raise MedicalDocumentTooLargeError(
                "Certification document must be non-empty and under 10 MB."
            )

        MedicalDocumentScanner.scan(content)
        ext = ".pdf" if normalized_type == "application/pdf" else ".png" if "png" in normalized_type else ".jpg"
        storage_key = f"technicians/{technician_user_id}/cert-{uuid4().hex}{ext}"

        with SessionLocal() as session:
            row = session.execute(
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(User.id == technician_user_id, User.role == "radiology_technician")
            ).first()
            if row is None:
                raise ResourceNotFoundError("Radiology technician not found.")
            user, profile = row

            MedicalDocumentStorage.upload(
                storage_key=storage_key, content=content, content_type=normalized_type
            )
            profile.certification_document_key = storage_key
            AuditService.record(
                session,
                actor_user_id=admin_user.id,
                action="radiology_technician.certification_uploaded",
                resource_type="technician_profile",
                resource_id=profile.id,
            )
            session.commit()
            session.refresh(user)
            session.refresh(profile)
            return cls._to_tech_response(user, profile)

    @staticmethod
    def get_certification_download_url(*, technician_user_id: str) -> str:
        init_db()
        with SessionLocal() as session:
            profile = session.scalar(
                select(TechnicianProfile).where(TechnicianProfile.user_id == technician_user_id)
            )
            if profile is None or not profile.certification_document_key:
                raise ResourceNotFoundError("Technician certification document not found.")
            return MedicalDocumentStorage.create_download_url(
                storage_key=profile.certification_document_key,
                expires_in=DOWNLOAD_URL_TTL_SECONDS,
            )

    @classmethod
    def verify_technician(
        cls,
        *,
        admin_user: User,
        technician_user_id: str,
        payload: TechnicianVerificationRequest,
    ) -> TechnicianProfileResponse:
        init_db()
        with SessionLocal() as session:
            row = session.execute(
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(User.id == technician_user_id, User.role == "radiology_technician")
            ).first()
            if row is None:
                raise ResourceNotFoundError("Radiology technician not found.")
            user, profile = row
            profile.verification_status = payload.status
            profile.reviewer_note = payload.reviewer_note.strip() if payload.reviewer_note else None
            profile.verified_at = (
                datetime.now(timezone.utc) if payload.status == "approved" else None
            )
            AuditService.record(
                session,
                actor_user_id=admin_user.id,
                action=f"radiology_technician.{payload.status}",
                resource_type="technician_profile",
                resource_id=profile.id,
            )
            session.commit()
            session.refresh(user)
            session.refresh(profile)
            return cls._to_tech_response(user, profile)

    @classmethod
    def set_technician_activation(
        cls,
        *,
        admin_user: User,
        technician_user_id: str,
        payload: TechnicianActivationRequest,
    ) -> TechnicianProfileResponse:
        init_db()
        with SessionLocal() as session:
            row = session.execute(
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(User.id == technician_user_id, User.role == "radiology_technician")
            ).first()
            if row is None:
                raise ResourceNotFoundError("Radiology technician not found.")
            user, profile = row
            user.is_active = payload.is_active
            AuditService.record(
                session,
                actor_user_id=admin_user.id,
                action=(
                    "radiology_technician.activated"
                    if payload.is_active
                    else "radiology_technician.deactivated"
                ),
                resource_type="user",
                resource_id=user.id,
            )
            session.commit()
            session.refresh(user)
            session.refresh(profile)
            return cls._to_tech_response(user, profile)

    @staticmethod
    def list_approved_doctors() -> list[RadiologyOverviewOption]:
        init_db()
        with SessionLocal() as session:
            rows = session.execute(
                select(User, DoctorVerification)
                .join(DoctorVerification, DoctorVerification.doctor_id == User.id)
                .where(
                    User.role == "doctor",
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    DoctorVerification.status == "approved",
                )
                .order_by(User.full_name.asc())
            ).all()
            return [
                RadiologyOverviewOption(
                    id=user.id,
                    full_name=user.full_name,
                    subtitle=ver.specialty,
                    metadata={"issuing_region": ver.issuing_region},
                )
                for user, ver in rows
            ]

    @staticmethod
    def search_verified_technicians(*, query: str | None = None) -> list[TechnicianProfileResponse]:
        init_db()
        with SessionLocal() as session:
            stmt = (
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(
                    User.role == "radiology_technician",
                    User.is_active.is_(True),
                    User.deleted_at.is_(None),
                    TechnicianProfile.verification_status == "approved",
                )
            )
            if query and query.strip():
                like = f"%{query.strip().lower()}%"
                stmt = stmt.where(
                    or_(
                        func.lower(User.full_name).like(like),
                        func.lower(TechnicianProfile.diagnostic_centre).like(like),
                        func.lower(TechnicianProfile.qualification).like(like),
                    )
                )
            rows = session.execute(stmt.order_by(User.full_name.asc())).all()
            return [RadiologyService._to_tech_response(u, p) for u, p in rows]

    @staticmethod
    def _build_connection_response(
        session: Session, conn: DoctorTechnicianConnection
    ) -> DoctorTechnicianConnectionResponse:
        doctor = session.get(User, conn.doctor_id)
        tech_user = session.get(User, conn.technician_id)
        tech_profile = session.scalar(
            select(TechnicianProfile).where(TechnicianProfile.user_id == conn.technician_id)
        )
        return DoctorTechnicianConnectionResponse(
            id=conn.id,
            doctor_id=conn.doctor_id,
            doctor_name=doctor.full_name if doctor else "Doctor",
            technician_id=conn.technician_id,
            technician_name=tech_user.full_name if tech_user else "Technician",
            technician_diagnostic_centre=(
                tech_profile.diagnostic_centre if tech_profile else "Diagnostic Centre"
            ),
            technician_qualification=tech_profile.qualification if tech_profile else "",
            initiated_by=conn.initiated_by,
            status=conn.status,
            created_at=conn.created_at,
            responded_at=conn.responded_at,
        )

    @classmethod
    def create_connection(
        cls,
        *,
        actor: User,
        doctor_id: str | None,
        technician_id: str | None,
    ) -> DoctorTechnicianConnectionResponse:
        init_db()
        with SessionLocal() as session:
            if actor.role == "doctor":
                if not technician_id:
                    raise ConflictError("technician_id is required.")
                resolved_doctor_id = actor.id
                resolved_tech_id = technician_id
                initiated_by = "doctor"
            elif actor.role == "radiology_technician":
                if not doctor_id:
                    raise ConflictError("doctor_id is required.")
                resolved_doctor_id = doctor_id
                resolved_tech_id = actor.id
                initiated_by = "technician"
            else:
                raise ResourceNotFoundError("Role cannot create technician connections.")

            tech_row = session.execute(
                select(User, TechnicianProfile)
                .join(TechnicianProfile, TechnicianProfile.user_id == User.id)
                .where(
                    User.id == resolved_tech_id,
                    User.role == "radiology_technician",
                    User.is_active.is_(True),
                )
            ).first()
            if tech_row is None:
                raise ResourceNotFoundError("Verified radiology technician not found.")
            _, tech_profile = tech_row
            if tech_profile.verification_status != "approved":
                raise ConflictError("Only verified technicians can connect with doctors.")

            doctor = session.get(User, resolved_doctor_id)
            if doctor is None or doctor.role != "doctor" or not doctor.is_active:
                raise ResourceNotFoundError("Doctor not found.")

            existing = session.scalar(
                select(DoctorTechnicianConnection).where(
                    DoctorTechnicianConnection.doctor_id == resolved_doctor_id,
                    DoctorTechnicianConnection.technician_id == resolved_tech_id,
                    DoctorTechnicianConnection.status.in_(("pending", "active")),
                )
            )
            if existing is not None:
                raise ConflictError("A connection or pending request already exists.")

            conn = DoctorTechnicianConnection(
                id=str(uuid4()),
                doctor_id=resolved_doctor_id,
                technician_id=resolved_tech_id,
                initiated_by=initiated_by,
                status="pending",
            )
            session.add(conn)
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action="radiology_connection.requested",
                resource_type="doctor_technician_connection",
                resource_id=conn.id,
            )
            session.commit()
            session.refresh(conn)
            return cls._build_connection_response(session, conn)

    @classmethod
    def list_connections(cls, *, actor: User) -> list[DoctorTechnicianConnectionResponse]:
        init_db()
        with SessionLocal() as session:
            stmt = select(DoctorTechnicianConnection)
            if actor.role == "doctor":
                stmt = stmt.where(DoctorTechnicianConnection.doctor_id == actor.id)
            elif actor.role == "radiology_technician":
                stmt = stmt.where(DoctorTechnicianConnection.technician_id == actor.id)
            else:
                return []
            rows = session.scalars(stmt.order_by(DoctorTechnicianConnection.created_at.desc())).all()
            return [cls._build_connection_response(session, row) for row in rows]

    @classmethod
    def act_on_connection(
        cls, *, actor: User, connection_id: str, action: str
    ) -> DoctorTechnicianConnectionResponse:
        init_db()
        with SessionLocal() as session:
            conn = session.get(DoctorTechnicianConnection, connection_id)
            if conn is None or actor.id not in (conn.doctor_id, conn.technician_id):
                raise ResourceNotFoundError("Connection request not found.")

            now = datetime.now(timezone.utc)
            if action == "disconnect":
                if conn.status != "active":
                    raise ConflictError("Only active connections can be disconnected.")
                conn.status = "disconnected"
                conn.responded_at = now
                # Revoke active case authorizations when disconnected
                auths = session.scalars(
                    select(RadiologyCaseAuthorization).where(
                        RadiologyCaseAuthorization.doctor_id == conn.doctor_id,
                        RadiologyCaseAuthorization.technician_id == conn.technician_id,
                        RadiologyCaseAuthorization.active.is_(True),
                    )
                ).all()
                for auth in auths:
                    auth.active = False
            elif action in ("accept", "reject"):
                if conn.status != "pending":
                    raise ConflictError("Connection request is no longer pending.")
                if conn.initiated_by == "technician" and actor.id != conn.doctor_id:
                    raise ConflictError("Only the doctor can accept or reject this request.")
                if conn.initiated_by == "doctor" and actor.id not in (
                    conn.technician_id,
                    conn.doctor_id,
                ):
                    raise ConflictError("Not authorized to respond to this connection request.")
                conn.status = "active" if action == "accept" else "rejected"
                conn.responded_at = now
            else:
                raise ConflictError("Unsupported connection action.")

            AuditService.record(
                session,
                actor_user_id=actor.id,
                action=f"radiology_connection.{action}",
                resource_type="doctor_technician_connection",
                resource_id=conn.id,
            )
            session.commit()
            session.refresh(conn)
            return cls._build_connection_response(session, conn)

    @staticmethod
    def authorize_case(
        *, doctor: User, technician_id: str, patient_id: str, scan_type: str
    ) -> RadiologyCaseAuthResponse:
        init_db()
        with SessionLocal() as session:
            active_conn = session.scalar(
                select(DoctorTechnicianConnection).where(
                    DoctorTechnicianConnection.doctor_id == doctor.id,
                    DoctorTechnicianConnection.technician_id == technician_id,
                    DoctorTechnicianConnection.status == "active",
                )
            )
            if active_conn is None:
                raise ConflictError(
                    "You must have an active connection with this technician first."
                )

            care_conn = session.scalar(
                select(CareConnection).where(
                    CareConnection.doctor_id == doctor.id,
                    CareConnection.patient_id == patient_id,
                    CareConnection.status == "accepted",
                )
            )
            if care_conn is None:
                raise ResourceNotFoundError(
                    "Patient is not connected to your care. Authorization denied."
                )

            existing = session.scalar(
                select(RadiologyCaseAuthorization).where(
                    RadiologyCaseAuthorization.doctor_id == doctor.id,
                    RadiologyCaseAuthorization.technician_id == technician_id,
                    RadiologyCaseAuthorization.patient_id == patient_id,
                    RadiologyCaseAuthorization.scan_type == scan_type,
                    RadiologyCaseAuthorization.active.is_(True),
                )
            )
            patient = session.get(User, patient_id)
            patient_name = patient.full_name if patient else "Patient"
            if existing is not None:
                return RadiologyCaseAuthResponse(
                    id=existing.id,
                    doctor_id=existing.doctor_id,
                    technician_id=existing.technician_id,
                    patient_id=existing.patient_id,
                    patient_name=patient_name,
                    scan_type=existing.scan_type,
                    active=existing.active,
                    created_at=existing.created_at,
                )

            auth = RadiologyCaseAuthorization(
                id=str(uuid4()),
                doctor_id=doctor.id,
                technician_id=technician_id,
                patient_id=patient_id,
                scan_type=scan_type,
                active=True,
            )
            session.add(auth)
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="radiology_case.authorized",
                resource_type="radiology_case_authorization",
                resource_id=auth.id,
            )
            session.commit()
            session.refresh(auth)
            return RadiologyCaseAuthResponse(
                id=auth.id,
                doctor_id=auth.doctor_id,
                technician_id=auth.technician_id,
                patient_id=auth.patient_id,
                patient_name=patient_name,
                scan_type=auth.scan_type,
                active=auth.active,
                created_at=auth.created_at,
            )

    @staticmethod
    def list_case_authorizations(*, actor: User) -> list[RadiologyCaseAuthResponse]:
        init_db()
        with SessionLocal() as session:
            stmt = select(RadiologyCaseAuthorization).where(
                RadiologyCaseAuthorization.active.is_(True)
            )
            if actor.role == "doctor":
                stmt = stmt.where(RadiologyCaseAuthorization.doctor_id == actor.id)
            elif actor.role == "radiology_technician":
                stmt = stmt.where(RadiologyCaseAuthorization.technician_id == actor.id)
            else:
                return []
            rows = session.scalars(stmt.order_by(RadiologyCaseAuthorization.created_at.desc())).all()
            patient_ids = {r.patient_id for r in rows}
            patients = (
                {
                    u.id: u.full_name
                    for u in session.scalars(select(User).where(User.id.in_(patient_ids))).all()
                }
                if patient_ids
                else {}
            )
            return [
                RadiologyCaseAuthResponse(
                    id=r.id,
                    doctor_id=r.doctor_id,
                    technician_id=r.technician_id,
                    patient_id=r.patient_id,
                    patient_name=patients.get(r.patient_id, "Patient"),
                    scan_type=r.scan_type,
                    active=r.active,
                    created_at=r.created_at,
                )
                for r in rows
            ]

    @staticmethod
    def revoke_case_authorization(*, doctor: User, auth_id: str) -> None:
        init_db()
        with SessionLocal() as session:
            auth = session.get(RadiologyCaseAuthorization, auth_id)
            if auth is None or auth.doctor_id != doctor.id:
                raise ResourceNotFoundError("Case authorization not found.")
            auth.active = False
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="radiology_case.revoked",
                resource_type="radiology_case_authorization",
                resource_id=auth.id,
            )
            session.commit()

    @classmethod
    def submit_xray(
        cls,
        *,
        actor: User,
        assigned_radiologist_id: str,
        scan_date: date,
        scan_type: str,
        patient_id: str | None,
        notes: str | None,
        filename: str,
        content_type: str | None,
        content: bytes,
    ) -> RadiologySubmissionResponse:
        init_db()
        if not content or len(content) > MAX_XRAY_BYTES:
            raise MedicalDocumentTooLargeError("X-ray image must be non-empty and under 15 MB.")
        try:
            validate_xray_image_bytes(content)
        except ValueError as exc:
            raise InvalidXrayImageError("Uploaded file is not a valid image.") from exc

        from io import BytesIO
        from PIL import Image

        with Image.open(BytesIO(content)) as probe:
            fmt = (probe.format or "").upper()
        if fmt == "WEBP":
            with Image.open(BytesIO(content)) as webp_img:
                png_buf = BytesIO()
                webp_img.convert("RGB").save(png_buf, format="PNG")
                content = png_buf.getvalue()
            fmt = "PNG"
        fmt_to_mime = {"PNG": "image/png", "JPEG": "image/jpeg"}
        if fmt not in fmt_to_mime:
            raise InvalidXrayImageError("X-ray image must be PNG, JPEG, or WEBP.")
        normalized_type = fmt_to_mime[fmt]

        MedicalDocumentScanner.scan(content)
        image_sha256 = hashlib.sha256(content).hexdigest()

        with SessionLocal() as session:
            radiologist = session.execute(
                select(User, DoctorVerification)
                .join(DoctorVerification, DoctorVerification.doctor_id == User.id)
                .where(
                    User.id == assigned_radiologist_id,
                    User.role == "doctor",
                    User.is_active.is_(True),
                    DoctorVerification.status == "approved",
                )
            ).first()
            if radiologist is None:
                raise ResourceNotFoundError("Selected radiologist is unavailable.")

            if actor.role == "patient":
                resolved_patient_id = actor.id
                upload_source = "patient"
                verification_status = "awaiting_verification"
            elif actor.role == "radiology_technician":
                profile = session.scalar(
                    select(TechnicianProfile).where(TechnicianProfile.user_id == actor.id)
                )
                if profile is None or profile.verification_status != "approved" or not actor.is_active:
                    raise ConflictError("Only verified and active technicians can upload scans.")
                if not patient_id:
                    raise ConflictError("patient_id is required for technician uploads.")
                active_conn = session.scalar(
                    select(DoctorTechnicianConnection).where(
                        DoctorTechnicianConnection.doctor_id == assigned_radiologist_id,
                        DoctorTechnicianConnection.technician_id == actor.id,
                        DoctorTechnicianConnection.status == "active",
                    )
                )
                if active_conn is None:
                    raise ConflictError(
                        "You must have an active connection with the selected radiologist."
                    )
                case_auth = session.scalar(
                    select(RadiologyCaseAuthorization).where(
                        RadiologyCaseAuthorization.doctor_id == assigned_radiologist_id,
                        RadiologyCaseAuthorization.technician_id == actor.id,
                        RadiologyCaseAuthorization.patient_id == patient_id,
                        RadiologyCaseAuthorization.active.is_(True),
                    )
                )
                if case_auth is None:
                    raise ConflictError(
                        "You are not authorized to upload scans for this patient."
                    )
                resolved_patient_id = patient_id
                upload_source = "technician"
                verification_status = "technician_verified_source"
            else:
                raise ConflictError("Only patients or radiology technicians can upload X-rays.")

            ext = ".png" if "png" in normalized_type else ".webp" if "webp" in normalized_type else ".jpg"
            submission_id = str(uuid4())
            storage_key = f"radiology/{resolved_patient_id}/{submission_id}{ext}"
            MedicalDocumentStorage.upload(
                storage_key=storage_key, content=content, content_type=normalized_type
            )

            screening = screen_chest_xray(content, scan_type=scan_type)
            submission = RadiologySubmission(
                id=submission_id,
                patient_id=resolved_patient_id,
                assigned_radiologist_id=assigned_radiologist_id,
                uploaded_by_user_id=actor.id,
                upload_source=upload_source,
                scan_type=scan_type,
                scan_date=scan_date,
                notes=notes.strip() if notes else None,
                storage_key=storage_key,
                content_type=normalized_type,
                size_bytes=len(content),
                image_sha256=image_sha256,
                verification_status=verification_status,
                ai_status=screening["status"],
                ai_findings_json=json.dumps(screening),
                ai_message=screening["message"],
                review_status="pending_review",
            )
            session.add(submission)
            AuditService.record(
                session,
                actor_user_id=actor.id,
                action=f"radiology_submission.created_{upload_source}",
                resource_type="radiology_submission",
                resource_id=submission.id,
            )
            session.commit()
            session.refresh(submission)
            return cls._build_submission_response(
                session, submission, actor=actor, include_download_url=False
            )

    @classmethod
    def _build_submission_response(
        cls,
        session: Session,
        sub: RadiologySubmission,
        *,
        actor: User,
        include_download_url: bool,
    ) -> RadiologySubmissionResponse:
        user_ids = {sub.patient_id, sub.assigned_radiologist_id, sub.uploaded_by_user_id}
        users = {
            u.id: u.full_name
            for u in session.scalars(select(User).where(User.id.in_(user_ids))).all()
        }
        dups = session.scalars(
            select(RadiologySubmission.id).where(
                RadiologySubmission.patient_id == sub.patient_id,
                RadiologySubmission.image_sha256 == sub.image_sha256,
                RadiologySubmission.id != sub.id,
            )
        ).all()

        ai_screening: RadiologyScreeningOutput | None = None
        if sub.ai_findings_json:
            try:
                ai_screening = RadiologyScreeningOutput(**json.loads(sub.ai_findings_json))
            except Exception:
                ai_screening = None

        report_row = session.scalar(
            select(RadiologyReport).where(
                RadiologyReport.submission_id == sub.id,
                RadiologyReport.is_verified.is_(True),
            )
        )
        report_resp: RadiologyReportResponse | None = None
        if report_row is not None:
            rad_user = session.get(User, report_row.radiologist_id)
            confirmed = []
            if report_row.confirmed_findings_json:
                try:
                    confirmed = json.loads(report_row.confirmed_findings_json)
                except Exception:
                    confirmed = []
            report_resp = RadiologyReportResponse(
                id=report_row.id,
                submission_id=report_row.submission_id,
                radiologist_id=report_row.radiologist_id,
                radiologist_name=rad_user.full_name if rad_user else "Radiologist",
                confirmed_findings=confirmed,
                interpretation=report_row.interpretation,
                comments=report_row.comments,
                is_verified=report_row.is_verified,
                verified_at=report_row.verified_at,
            )

        download_url: str | None = None
        if include_download_url and actor.role in ("patient", "doctor"):
            download_url = MedicalDocumentStorage.create_download_url(
                storage_key=sub.storage_key, expires_in=DOWNLOAD_URL_TTL_SECONDS
            )

        return RadiologySubmissionResponse(
            id=sub.id,
            patient_id=sub.patient_id,
            patient_name=users.get(sub.patient_id, "Patient"),
            assigned_radiologist_id=sub.assigned_radiologist_id,
            assigned_radiologist_name=users.get(sub.assigned_radiologist_id, "Radiologist"),
            uploaded_by_user_id=sub.uploaded_by_user_id,
            uploaded_by_name=users.get(sub.uploaded_by_user_id, "Uploader"),
            upload_source="technician" if sub.upload_source == "technician" else "patient",
            upload_source_label=(
                "Uploaded by Technician"
                if sub.upload_source == "technician"
                else "Uploaded by Patient"
            ),
            scan_type=sub.scan_type,
            scan_date=sub.scan_date,
            notes=sub.notes,
            content_type=sub.content_type,
            size_bytes=sub.size_bytes,
            verification_status=sub.verification_status,
            ai_status=sub.ai_status,
            ai_screening=ai_screening,
            ai_message=sub.ai_message,
            review_status=sub.review_status,
            duplicate_warning=len(dups) > 0,
            duplicate_submission_ids=list(dups),
            image_download_url=download_url,
            report=report_resp,
            created_at=sub.created_at,
        )

    @classmethod
    def list_submissions(
        cls,
        *,
        actor: User,
        patient_id: str | None = None,
        upload_source: str | None = None,
        review_status: str | None = None,
        scan_date_from: date | None = None,
        scan_date_to: date | None = None,
    ) -> list[RadiologySubmissionResponse]:
        init_db()
        with SessionLocal() as session:
            stmt = select(RadiologySubmission)
            if actor.role == "patient":
                stmt = stmt.where(RadiologySubmission.patient_id == actor.id)
            elif actor.role == "radiology_technician":
                stmt = stmt.where(RadiologySubmission.uploaded_by_user_id == actor.id)
            elif actor.role == "doctor":
                stmt = stmt.where(RadiologySubmission.assigned_radiologist_id == actor.id)
            else:
                raise ResourceNotFoundError("Submissions are not accessible for this role.")

            if patient_id:
                stmt = stmt.where(RadiologySubmission.patient_id == patient_id)
            if upload_source:
                stmt = stmt.where(RadiologySubmission.upload_source == upload_source)
            if review_status:
                stmt = stmt.where(RadiologySubmission.review_status == review_status)
            if scan_date_from:
                stmt = stmt.where(RadiologySubmission.scan_date >= scan_date_from)
            if scan_date_to:
                stmt = stmt.where(RadiologySubmission.scan_date <= scan_date_to)

            rows = session.scalars(stmt.order_by(RadiologySubmission.created_at.desc())).all()
            return [
                cls._build_submission_response(session, row, actor=actor, include_download_url=False)
                for row in rows
            ]

    @classmethod
    def get_submission_detail(
        cls, *, actor: User, submission_id: str
    ) -> RadiologySubmissionResponse:
        init_db()
        with SessionLocal() as session:
            sub = session.get(RadiologySubmission, submission_id)
            if sub is None:
                raise ResourceNotFoundError("Radiology submission not found.")

            if actor.role == "patient" and sub.patient_id != actor.id:
                raise ResourceNotFoundError("Radiology submission not found.")
            if actor.role == "radiology_technician" and sub.uploaded_by_user_id != actor.id:
                raise ResourceNotFoundError("Radiology submission not found.")
            if actor.role == "doctor" and sub.assigned_radiologist_id != actor.id:
                raise ResourceNotFoundError("Radiology submission not found.")

            return cls._build_submission_response(
                session, sub, actor=actor, include_download_url=True
            )

    @classmethod
    def verify_and_submit_report(
        cls, *, doctor: User, submission_id: str, payload: RadiologyReportRequest
    ) -> RadiologySubmissionResponse:
        init_db()
        with SessionLocal() as session:
            sub = session.get(RadiologySubmission, submission_id)
            if sub is None or sub.assigned_radiologist_id != doctor.id:
                raise ResourceNotFoundError("Radiology submission not found.")

            report = session.scalar(
                select(RadiologyReport).where(RadiologyReport.submission_id == sub.id)
            )
            now = datetime.now(timezone.utc)
            if report is None:
                report = RadiologyReport(
                    id=str(uuid4()),
                    submission_id=sub.id,
                    radiologist_id=doctor.id,
                    confirmed_findings_json=json.dumps(payload.confirmed_findings),
                    interpretation=payload.interpretation.strip(),
                    comments=payload.comments.strip() if payload.comments else None,
                    is_verified=True,
                    verified_at=now,
                )
                session.add(report)
            else:
                report.radiologist_id = doctor.id
                report.confirmed_findings_json = json.dumps(payload.confirmed_findings)
                report.interpretation = payload.interpretation.strip()
                report.comments = payload.comments.strip() if payload.comments else None
                report.is_verified = True
                report.verified_at = now

            sub.review_status = "verified"
            AuditService.record(
                session,
                actor_user_id=doctor.id,
                action="radiology_report.verified",
                resource_type="radiology_report",
                resource_id=report.id,
            )
            session.commit()
            session.refresh(sub)
            return cls._build_submission_response(
                session, sub, actor=doctor, include_download_url=True
            )
