"""Doctor availability and patient feedback endpoints."""

from datetime import date, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import require_roles
from app.core.config import settings
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.doctor_availability import (
    AvailabilityResponse,
    AvailabilityUpdate,
    AppointmentSlot,
    DoctorFeedbackCreate,
    DoctorFeedbackResponse,
    DoctorFeedbackSummary,
)
from app.services.doctor_feature_service import DoctorFeatureService
from app.services.errors import ConflictError, ResourceNotFoundError

router = APIRouter()


@router.put("/doctor/availability", response_model=list[AvailabilityResponse], tags=["availability"])
def update_my_availability(payload: AvailabilityUpdate, doctor: User = Depends(require_roles("doctor"))):
    try:
        return DoctorFeatureService.set_availability(doctor, payload.blocks)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/doctor/availability", response_model=list[AvailabilityResponse], tags=["availability"])
def get_my_availability(doctor: User = Depends(require_roles("doctor"))):
    from sqlalchemy import select
    from app.db.session import SessionLocal, init_db
    from app.models.doctor_availability import DoctorAvailability

    init_db()
    with SessionLocal() as session:
        rows = session.scalars(select(DoctorAvailability).where(DoctorAvailability.doctor_id == doctor.id).order_by(DoctorAvailability.weekday, DoctorAvailability.starts_at)).all()
        return [AvailabilityResponse(id=row.id, weekday=row.weekday, starts_at=row.starts_at, ends_at=row.ends_at, timezone=row.timezone) for row in rows]


@router.get("/doctors/{doctor_id}/availability", response_model=list[AppointmentSlot], tags=["availability"])
def list_doctor_slots(
    doctor_id: str,
    from_date: date = Query(...),
    to_date: date = Query(...),
    duration_minutes: int = Query(default=30, ge=15, le=120),
    patient: User = Depends(require_roles("patient")),
):
    from sqlalchemy import select
    from app.db.session import SessionLocal
    from app.models.care_connection import CareConnection

    if to_date < from_date or to_date > from_date + timedelta(days=30):
        raise HTTPException(status_code=422, detail="Select a date range of up to 31 days.")
    with SessionLocal() as session:
        connection = session.scalars(select(CareConnection).where(CareConnection.patient_id == patient.id, CareConnection.doctor_id == doctor_id, CareConnection.status == "accepted")).first()
        if connection is None:
            raise HTTPException(status_code=404, detail="Active care connection not found.")
    try:
        return DoctorFeatureService.get_availability(doctor_id, from_date=from_date, to_date=to_date, duration_minutes=duration_minutes)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/appointment-feedback", response_model=DoctorFeedbackResponse, status_code=status.HTTP_201_CREATED, tags=["feedback"])
def submit_appointment_feedback(payload: DoctorFeedbackCreate, patient: User = Depends(require_roles("patient"))):
    enforce_user_rate_limit(patient.id, scope="appointment.feedback", max_requests=settings.appointment_feedback_user_rate_limit, window_seconds=3600)
    try:
        return DoctorFeatureService.create_feedback(patient, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/doctors/{doctor_id}/feedback", response_model=DoctorFeedbackSummary, tags=["feedback"])
def get_doctor_feedback(doctor_id: str, limit: int = Query(default=20, ge=1, le=100), user: User = Depends(require_roles("patient", "doctor"))):
    summary = DoctorFeatureService.feedback_summary(doctor_id, limit=limit)
    if user.role != "doctor" or user.id != doctor_id:
        summary.reviews = []
    return summary
