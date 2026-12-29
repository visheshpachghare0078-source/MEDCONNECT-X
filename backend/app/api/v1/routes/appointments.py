"""Patient and doctor appointment endpoints."""

import logging
from datetime import datetime

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, Field
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.appointments import (
    AppointmentCreate, AppointmentDecision, AppointmentResponse,
    AppointmentRescheduleCreate, AppointmentRescheduleDecision,
)
from app.schemas.video_calls import VideoCallSessionResponse
from app.services.appointment_service import AppointmentService
from app.services.errors import (
    ConflictError,
    ResourceNotFoundError,
    VideoCallUnavailableError,
)
from app.services.video_call_service import VideoCallService

router = APIRouter()
logger = logging.getLogger(__name__)


@router.post(
    "/appointments",
    response_model=AppointmentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["appointments"],
)
def request_appointment(
    payload: AppointmentCreate,
    patient: User = Depends(require_roles("patient")),
) -> AppointmentResponse:
    try:
        return AppointmentService.create(patient, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/appointments",
    response_model=list[AppointmentResponse],
    tags=["appointments"],
)
def list_appointments(
    limit: int = Query(default=50, ge=1, le=100),
    after_starts_at: datetime | None = Query(default=None),
    after_created_at: datetime | None = Query(default=None),
    after_appointment_id: str | None = Query(default=None, min_length=1, max_length=64),
    user: User = Depends(require_roles("patient", "doctor")),
) -> list[AppointmentResponse]:
    cursor_values = (after_starts_at, after_created_at, after_appointment_id)
    if any(value is not None for value in cursor_values) and not all(
        value is not None for value in cursor_values
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="after_starts_at, after_created_at, and after_appointment_id must be provided together.",
        )
    if any(
        value is not None and (value.tzinfo is None or value.utcoffset() is None)
        for value in (after_starts_at, after_created_at)
    ):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Appointment cursor timestamps must include a timezone.",
        )
    return AppointmentService.list_for_user(
        user,
        limit=limit,
        after_starts_at=after_starts_at,
        after_created_at=after_created_at,
        after_appointment_id=after_appointment_id,
    )


@router.patch(
    "/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    tags=["appointments"],
)
def respond_to_appointment(
    appointment_id: str,
    payload: AppointmentDecision,
    doctor: User = Depends(require_roles("doctor")),
) -> AppointmentResponse:
    try:
        return AppointmentService.respond(doctor, appointment_id, payload.decision)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.delete(
    "/appointments/{appointment_id}",
    response_model=AppointmentResponse,
    tags=["appointments"],
)
def cancel_appointment(
    appointment_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> AppointmentResponse:
    try:
        return AppointmentService.cancel(user, appointment_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post("/appointments/{appointment_id}/reschedule", response_model=AppointmentResponse, tags=["appointments"])
def request_reschedule(
    appointment_id: str,
    payload: AppointmentRescheduleCreate,
    user: User = Depends(require_roles("patient", "doctor")),
) -> AppointmentResponse:
    try:
        return AppointmentService.request_reschedule(user, appointment_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.patch("/appointments/{appointment_id}/reschedule", response_model=AppointmentResponse, tags=["appointments"])
def respond_to_reschedule(
    appointment_id: str,
    payload: AppointmentRescheduleDecision,
    user: User = Depends(require_roles("patient", "doctor")),
) -> AppointmentResponse:
    try:
        return AppointmentService.respond_to_reschedule(user, appointment_id, payload.decision)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.post(
    "/appointments/{appointment_id}/video-session",
    response_model=VideoCallSessionResponse,
    tags=["appointments"],
)
def create_video_session(
    appointment_id: str,
    user: User = Depends(require_roles("patient", "doctor")),
) -> VideoCallSessionResponse:
    enforce_user_rate_limit(
        user.id,
        scope="video_session.create",
        max_requests=settings.video_session_user_rate_limit,
        window_seconds=settings.video_session_user_rate_window_seconds,
    )
    try:
        return VideoCallService.create_session(user, appointment_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except VideoCallUnavailableError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except SQLAlchemyError as exc:
        logger.exception("Video session request failed while accessing appointment data.")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Video calling is temporarily unavailable. Please try again.",
        ) from exc


class AppointmentUrgencyRequest(BaseModel):
    """Rule-based clinical urgency assessment payload (decoupled from X-ray scores)."""

    symptoms: list[str] = Field(min_length=1, max_length=20)
    severity: Literal["mild", "moderate", "severe"] = "mild"
    duration_days: int = Field(default=1, ge=0, le=365)
    worsening: bool = False
    age: int | None = Field(default=None, ge=0, le=125)
    chronic_conditions: list[str] = Field(default_factory=list, max_length=20)
    vulnerable: bool = False


@router.post("/appointments/urgency-assessment", tags=["appointments"])
def assess_appointment_urgency(
    payload: AppointmentUrgencyRequest,
    _user: User = Depends(require_roles("patient", "doctor")),
) -> dict[str, object]:
    """Evaluate appointment priority from clinical symptoms/red flags without AI X-ray scores."""
    return AppointmentService.assess_rule_based_urgency(
        symptoms=payload.symptoms,
        severity=payload.severity,
        duration_days=payload.duration_days,
        worsening=payload.worsening,
        age=payload.age,
        chronic_conditions=payload.chronic_conditions,
        vulnerable=payload.vulnerable,
    )
