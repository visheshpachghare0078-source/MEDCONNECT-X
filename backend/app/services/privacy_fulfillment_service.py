"""Fulfil privacy requests: export user data, anonymise an account, or mark a correction done.

Each operation is invoked by an MFA-protected administrator after manually reviewing
the request. Actions are:

- generate_export   – collect the user's own data into a portable dict and stamp the
                      request so the user can download it.
- fulfil_correction – mark the request resolved; the operator applies the correction
                      manually outside this system (medical data correction requires
                      human judgement).
- fulfil_deletion   – anonymise PII columns in `users` and `profiles`, revoke all
                      active sessions by bumping auth_token_version, and mark the
                      request resolved.

None of these operations delete audit events; the audit log is append-only.
"""

from __future__ import annotations

import hashlib
from datetime import datetime, timezone

from sqlalchemy import or_, select, update
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.care_connection import CareConnection
from app.models.medical_record import MedicalRecord
from app.models.prescription import Prescription
from app.models.privacy_request import PrivacyRequest
from app.models.profile import Profile
from app.models.user import User
from app.models.xray_study import XrayStudy
from app.schemas.privacy_requests import DataExportResponse, PrivacyRequestResponse
from app.services.audit_service import AuditService


class PrivacyFulfillmentService:
    # ------------------------------------------------------------------ helpers

    @staticmethod
    def _get_request(session: Session, request_id: str) -> PrivacyRequest | None:
        return session.scalar(
            select(PrivacyRequest)
            .where(PrivacyRequest.id == request_id)
            .with_for_update()
        )

    @staticmethod
    def _require_in_review(request: PrivacyRequest) -> None:
        if request.status != "in_review":
            raise ValueError(
                "Fulfilment is only allowed when the request status is 'in_review'."
            )

    @staticmethod
    def _mark_completed(
        session: Session,
        request: PrivacyRequest,
        reviewer_user_id: str,
        admin_notes: str | None,
    ) -> None:
        now = datetime.now(timezone.utc)
        request.status = "completed"
        request.updated_at = now
        request.resolved_at = now
        request.reviewer_user_id = reviewer_user_id
        if admin_notes is not None:
            request.admin_notes = admin_notes
        AuditService.record(
            session,
            actor_user_id=reviewer_user_id,
            action="privacy_request.fulfilled",
            resource_type="privacy_request",
            resource_id=request.id,
        )

    # ------------------------------------------------------------------ export

    @classmethod
    def generate_export(
        self,
        *,
        request_id: str,
        reviewer_user_id: str,
        admin_notes: str | None,
    ) -> tuple[PrivacyRequestResponse, DataExportResponse]:
        """Collect a user's own data into a portable export and mark the request completed."""
        init_db()
        with SessionLocal() as session:
            request = self._get_request(session, request_id)
            if request is None:
                raise LookupError("Privacy request not found.")
            self._require_in_review(request)
            if request.request_type != "access":
                raise ValueError("generate_export is only valid for 'access' requests.")

            user_id = request.user_id
            export = _collect_export(session, user_id)

            now = datetime.now(timezone.utc)
            request.export_completed_at = now
            self._mark_completed(session, request, reviewer_user_id, admin_notes)
            AuditService.record(
                session,
                actor_user_id=reviewer_user_id,
                action="privacy_request.export_generated",
                resource_type="user",
                resource_id=user_id,
            )
            session.commit()
            session.refresh(request)
            return PrivacyRequestResponse.model_validate(request), export

    # ---------------------------------------------------------------- deletion

    @classmethod
    def fulfil_deletion(
        self,
        *,
        request_id: str,
        reviewer_user_id: str,
        admin_notes: str | None,
    ) -> PrivacyRequestResponse:
        """Anonymise the user's PII and invalidate all their sessions."""
        init_db()
        with SessionLocal() as session:
            request = self._get_request(session, request_id)
            if request is None:
                raise LookupError("Privacy request not found.")
            self._require_in_review(request)
            if request.request_type != "deletion":
                raise ValueError("fulfil_deletion is only valid for 'deletion' requests.")

            user_id = request.user_id
            now = datetime.now(timezone.utc)

            # Anonymise the user row: replace PII with a one-way hash stub and
            # clear the name.  Keep the row so that foreign-key audit records
            # remain intact.
            stub_email = "deleted-" + hashlib.sha256(user_id.encode()).hexdigest()[:20] + "@deleted.invalid"
            session.execute(
                update(User)
                .where(User.id == user_id)
                .values(
                    email=stub_email,
                    full_name=None,
                    password_hash="!deleted",
                    mfa_secret_encrypted=None,
                    mfa_last_totp_step=None,
                    # Bump token version so every existing JWT is immediately invalid.
                    auth_token_version=User.auth_token_version + 1,
                    deleted_at=now,
                    anonymized_at=now,
                )
            )

            # Anonymise the profile row if present.
            session.execute(
                update(Profile)
                .where(Profile.user_id == user_id)
                .values(
                    display_name=None,
                    bio=None,
                    phone_number=None,
                    bio_public=False,
                )
            )

            self._mark_completed(session, request, reviewer_user_id, admin_notes)
            AuditService.record(
                session,
                actor_user_id=reviewer_user_id,
                action="privacy_request.account_anonymized",
                resource_type="user",
                resource_id=user_id,
            )
            session.commit()
            session.refresh(request)
            return PrivacyRequestResponse.model_validate(request)

    # -------------------------------------------------------------- correction

    @classmethod
    def fulfil_correction(
        self,
        *,
        request_id: str,
        reviewer_user_id: str,
        admin_notes: str | None,
    ) -> PrivacyRequestResponse:
        """Mark a correction request completed after the operator has applied it."""
        init_db()
        with SessionLocal() as session:
            request = self._get_request(session, request_id)
            if request is None:
                raise LookupError("Privacy request not found.")
            self._require_in_review(request)
            if request.request_type != "correction":
                raise ValueError("fulfil_correction is only valid for 'correction' requests.")

            self._mark_completed(session, request, reviewer_user_id, admin_notes)
            AuditService.record(
                session,
                actor_user_id=reviewer_user_id,
                action="privacy_request.correction_fulfilled",
                resource_type="privacy_request",
                resource_id=request_id,
            )
            session.commit()
            session.refresh(request)
            return PrivacyRequestResponse.model_validate(request)


# ---------------------------------------------------------------------------
# Private: assemble the export payload without loading sensitive credentials.
# ---------------------------------------------------------------------------

def _collect_export(session: Session, user_id: str) -> DataExportResponse:
    """Build a portable, PII-containing export dict for a user's access request."""
    user = session.get(User, user_id)
    profile = session.scalar(select(Profile).where(Profile.user_id == user_id))

    profile_data: dict = {}
    if user:
        profile_data["email"] = user.email
        profile_data["full_name"] = user.full_name
        profile_data["role"] = user.role
        profile_data["created_at"] = user.created_at.isoformat()
    if profile:
        profile_data["display_name"] = profile.display_name
        profile_data["specialty"] = profile.specialty
        profile_data["bio"] = profile.bio
        profile_data["phone_number"] = profile.phone_number

    records = session.scalars(
        select(MedicalRecord).where(MedicalRecord.patient_id == user_id)
    ).all()
    prescriptions = session.scalars(
        select(Prescription).where(
            (Prescription.patient_id == user_id) | (Prescription.doctor_id == user_id)
        )
    ).all()
    appointments = session.scalars(
        select(Appointment).where(
            (Appointment.patient_id == user_id) | (Appointment.doctor_id == user_id)
        )
    ).all()
    connections = session.scalars(
        select(CareConnection).where(
            (CareConnection.patient_id == user_id) | (CareConnection.doctor_id == user_id)
        )
    ).all()
    privacy_reqs = session.scalars(
        select(PrivacyRequest).where(PrivacyRequest.user_id == user_id)
    ).all()
    xray_studies = session.scalars(
        select(XrayStudy).where(
            or_(
                XrayStudy.patient_id == user_id,
                XrayStudy.uploaded_by_user_id == user_id,
                XrayStudy.radiologist_id == user_id,
            )
        )
    ).all()

    return DataExportResponse(
        generated_at=datetime.now(timezone.utc),
        user_id=user_id,
        profile=profile_data,
        xray_studies=[
            {
                "id": study.id,
                "patient_id": study.patient_id,
                "uploaded_by_user_id": study.uploaded_by_user_id,
                "content_type": study.content_type,
                "size_bytes": study.size_bytes,
                "model_name": study.model_name,
                "model_outputs": study.model_outputs,
                "analysis_status": study.analysis_status,
                "quality_warning": study.quality_warning,
                "radiologist_id": study.radiologist_id,
                "verified_findings": study.verified_findings,
                "radiologist_interpretation": study.radiologist_interpretation,
                "radiologist_comments": study.radiologist_comments,
                "verified_at": study.verified_at.isoformat()
                if study.verified_at
                else None,
                "final_report_id": study.final_report_id,
                "analyzed_at": study.analyzed_at.isoformat(),
                "created_at": study.created_at.isoformat(),
                "expires_at": study.expires_at.isoformat()
                if study.expires_at
                else None,
            }
            for study in xray_studies
        ],
        medical_records=[
            {
                "id": r.id,
                "title": r.title,
                "category": r.category,
                "recorded_on": str(r.recorded_on),
                "notes": r.notes,
                "created_at": r.created_at.isoformat(),
            }
            for r in records
        ],
        prescriptions=[
            {
                "id": p.id,
                "medication_name": p.medication_name,
                "dosage": p.dosage,
                "route": p.route,
                "frequency": p.frequency,
                "start_date": str(p.start_date),
                "end_date": str(p.end_date) if p.end_date else None,
                "instructions": p.instructions,
                "created_at": p.created_at.isoformat(),
            }
            for p in prescriptions
        ],
        appointments=[
            {
                "id": a.id,
                "status": a.status,
                "starts_at": a.starts_at.isoformat(),
                "ends_at": a.ends_at.isoformat(),
                "created_at": a.created_at.isoformat(),
            }
            for a in appointments
        ],
        connections=[
            {
                "id": c.id,
                "patient_id": c.patient_id,
                "doctor_id": c.doctor_id,
                "status": c.status,
                "requested_at": c.requested_at.isoformat(),
            }
            for c in connections
        ],
        privacy_requests=[
            {
                "id": pr.id,
                "request_type": pr.request_type,
                "status": pr.status,
                "created_at": pr.created_at.isoformat(),
            }
            for pr in privacy_reqs
        ],
    )
