"""Persistence operations for doctor verification requests."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.doctor_verification import DoctorVerification


class DoctorVerificationRepository:
    def __init__(self, session: Session):
        self.session = session

    def get_by_id(self, request_id: str) -> DoctorVerification | None:
        return self.session.query(DoctorVerification).filter(DoctorVerification.id == request_id).first()

    def get_latest_for_doctor(self, doctor_id: str) -> DoctorVerification | None:
        return (
            self.session.query(DoctorVerification)
            .filter(DoctorVerification.doctor_id == doctor_id)
            .order_by(DoctorVerification.submitted_at.desc())
            .first()
        )

    def get_active_for_doctor(self, doctor_id: str) -> DoctorVerification | None:
        return (
            self.session.query(DoctorVerification)
            .filter(
                DoctorVerification.doctor_id == doctor_id,
                DoctorVerification.status.in_(("pending", "approved")),
            )
            .first()
        )

    def is_verified(self, doctor_id: str) -> bool:
        return (
            self.session.query(DoctorVerification.id)
            .filter(
                DoctorVerification.doctor_id == doctor_id,
                DoctorVerification.status == "approved",
            )
            .first()
            is not None
        )

    def list_requests(self, status_filter: str | None = None) -> list[DoctorVerification]:
        query = self.session.query(DoctorVerification)
        if status_filter:
            query = query.filter(DoctorVerification.status == status_filter)
        return query.order_by(DoctorVerification.submitted_at.asc()).all()

    def create(
        self,
        *,
        request_id: str,
        doctor_id: str,
        specialty: str,
        license_number: str,
        issuing_region: str,
    ) -> DoctorVerification:
        request = DoctorVerification(
            id=request_id,
            doctor_id=doctor_id,
            specialty=specialty.strip(),
            license_number=license_number.strip(),
            issuing_region=issuing_region.strip(),
        )
        self.session.add(request)
        self.session.commit()
        self.session.refresh(request)
        return request

    def review(
        self,
        request: DoctorVerification,
        *,
        decision: str,
        reviewer_id: str,
        note: str | None,
    ) -> DoctorVerification:
        from datetime import datetime, timezone

        request.status = decision
        request.reviewed_at = datetime.now(timezone.utc)
        request.reviewed_by_user_id = reviewer_id
        request.reviewer_note = note.strip() if note else None
        self.session.commit()
        self.session.refresh(request)
        return request
