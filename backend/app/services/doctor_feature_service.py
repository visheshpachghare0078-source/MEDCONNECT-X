"""Doctor availability and post-appointment feedback use cases."""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import func, select

from app.db.session import SessionLocal, init_db
from app.models.appointment import Appointment
from app.models.appointment_feedback import AppointmentFeedback
from app.models.care_connection import CareConnection
from app.models.doctor_availability import DoctorAvailability
from app.models.doctor_verification import DoctorVerification
from app.models.user import User
from app.schemas.doctor_availability import (
    AvailabilityBlock,
    AvailabilityResponse,
    AppointmentSlot,
    DoctorFeedbackCreate,
    DoctorFeedbackResponse,
    DoctorFeedbackSummary,
)
from app.services.audit_service import AuditService
from app.services.errors import ConflictError, ResourceNotFoundError


class DoctorFeatureService:
    @staticmethod
    def set_availability(doctor: User, blocks: list[AvailabilityBlock]) -> list[AvailabilityResponse]:
        init_db()
        try:
            for block in blocks:
                ZoneInfo(block.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValueError("Each availability block must use a valid IANA timezone.") from exc
        occupied: set[tuple[int, str, str]] = set()
        for block in blocks:
            key = (block.weekday, block.starts_at, block.ends_at)
            if key in occupied:
                raise ValueError("Duplicate availability blocks are not allowed.")
            occupied.add(key)
        for index, block in enumerate(blocks):
            for other in blocks[index + 1 :]:
                if block.weekday == other.weekday and block.timezone == other.timezone and block.starts_at < other.ends_at and block.ends_at > other.starts_at:
                    raise ValueError("Availability blocks on the same day cannot overlap.")
        with SessionLocal() as session:
            session.query(DoctorAvailability).filter_by(doctor_id=doctor.id).delete()
            items = [DoctorAvailability(id=str(uuid4()), doctor_id=doctor.id, **block.model_dump()) for block in blocks]
            session.add_all(items)
            AuditService.record(session, actor_user_id=doctor.id, action="doctor.availability_updated", resource_type="doctor_availability", resource_id=doctor.id)
            session.commit()
            return [AvailabilityResponse(id=item.id, weekday=item.weekday, starts_at=item.starts_at, ends_at=item.ends_at, timezone=item.timezone) for item in items]

    @staticmethod
    def get_availability(doctor_id: str, *, from_date: date, to_date: date, duration_minutes: int) -> list[AppointmentSlot]:
        init_db()
        with SessionLocal() as session:
            doctor = session.get(User, doctor_id)
            verification = session.scalars(select(DoctorVerification).where(DoctorVerification.doctor_id == doctor_id).order_by(DoctorVerification.submitted_at.desc())).first()
            if doctor is None or doctor.role != "doctor" or verification is None or verification.status != "approved":
                raise ResourceNotFoundError("Verified doctor not found.")
            blocks = session.scalars(select(DoctorAvailability).where(DoctorAvailability.doctor_id == doctor_id)).all()
            busy = session.scalars(select(Appointment).where(Appointment.doctor_id == doctor_id, Appointment.status.in_(("pending", "confirmed")), Appointment.ends_at > datetime.now(timezone.utc))).all()
            slots: list[AppointmentSlot] = []
            day = from_date
            while day <= to_date:
                for block in blocks:
                    if block.weekday != day.weekday():
                        continue
                    zone = ZoneInfo(block.timezone)
                    start = datetime.combine(day, time.fromisoformat(block.starts_at), tzinfo=zone)
                    end = datetime.combine(day, time.fromisoformat(block.ends_at), tzinfo=zone)
                    cursor = start
                    step = timedelta(minutes=duration_minutes)
                    while cursor + step <= end:
                        slot_end = cursor + step
                        utc_start, utc_end = cursor.astimezone(timezone.utc), slot_end.astimezone(timezone.utc)
                        if utc_start > datetime.now(timezone.utc) and not any(
                            AppointmentServiceIntervals.overlap(utc_start, utc_end, item.starts_at, item.ends_at) for item in busy
                        ):
                            slots.append(AppointmentSlot(starts_at=utc_start, ends_at=utc_end))
                        cursor = slot_end
                day += timedelta(days=1)
            return sorted(slots, key=lambda slot: slot.starts_at)

    @staticmethod
    def create_feedback(patient: User, payload: DoctorFeedbackCreate) -> DoctorFeedbackResponse:
        init_db()
        with SessionLocal() as session:
            appointment = session.get(Appointment, payload.appointment_id)
            if appointment is None or appointment.patient_id != patient.id:
                raise ResourceNotFoundError("Appointment not found.")
            now = datetime.now(timezone.utc)
            end = appointment.ends_at if appointment.ends_at.tzinfo else appointment.ends_at.replace(tzinfo=timezone.utc)
            if appointment.status != "confirmed" or end > now:
                raise ConflictError("Feedback is available after a confirmed appointment has ended.")
            existing = session.scalars(select(AppointmentFeedback).where(AppointmentFeedback.appointment_id == appointment.id)).first()
            if existing:
                raise ConflictError("Feedback has already been submitted for this appointment.")
            item = AppointmentFeedback(id=str(uuid4()), appointment_id=appointment.id, patient_id=patient.id, doctor_id=appointment.doctor_id, rating=payload.rating, comment=payload.comment.strip() if payload.comment else None)
            session.add(item)
            AuditService.record(session, actor_user_id=patient.id, action="appointment.feedback_submitted", resource_type="appointment_feedback", resource_id=item.id)
            session.commit()
            session.refresh(item)
            return DoctorFeatureService._feedback_response(item)

    @staticmethod
    def feedback_summary(doctor_id: str, *, limit: int = 20) -> DoctorFeedbackSummary:
        init_db()
        with SessionLocal() as session:
            average, count = session.execute(select(func.avg(AppointmentFeedback.rating), func.count(AppointmentFeedback.id)).where(AppointmentFeedback.doctor_id == doctor_id)).one()
            items = session.scalars(select(AppointmentFeedback).where(AppointmentFeedback.doctor_id == doctor_id).order_by(AppointmentFeedback.created_at.desc()).limit(limit)).all()
            return DoctorFeedbackSummary(doctor_id=doctor_id, average_rating=float(average) if average is not None else None, review_count=count, reviews=[DoctorFeatureService._feedback_response(item) for item in items])

    @staticmethod
    def _feedback_response(item: AppointmentFeedback) -> DoctorFeedbackResponse:
        return DoctorFeedbackResponse(id=item.id, appointment_id=item.appointment_id, doctor_id=item.doctor_id, rating=item.rating, comment=item.comment, created_at=item.created_at)


class AppointmentServiceIntervals:
    @staticmethod
    def overlap(start: datetime, end: datetime, other_start: datetime, other_end: datetime) -> bool:
        if other_start.tzinfo is None:
            other_start = other_start.replace(tzinfo=timezone.utc)
        if other_end.tzinfo is None:
            other_end = other_end.replace(tzinfo=timezone.utc)
        return start < other_end and end > other_start
