"""Verified doctor discovery and credential review endpoints."""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from datetime import datetime

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.verification import (
    DoctorDirectoryItem,
    DoctorVerificationQueueItem,
    DoctorVerificationResponse,
    VerificationDecision,
    VerificationStatus,
    VerificationSubmission,
)
from app.services.doctor_verification_service import DoctorVerificationService
from app.services.errors import ConflictError, ResourceNotFoundError

router = APIRouter()


@router.get("/doctors", response_model=list[DoctorDirectoryItem], tags=["doctors"])
def list_verified_doctors(
    query: str | None = Query(
        default=None,
        max_length=100,
        description=(
            "Search verified doctors by name or an explicit specialty phrase "
            "such as 'heart doctor'. Specialty phrases map to verified directory labels; "
            "symptoms are not interpreted."
        ),
    ),
    specialty: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=25, ge=1, le=100),
    after_doctor_id: str | None = Query(default=None, min_length=1, max_length=64),
    available_weekday: int | None = Query(default=None, ge=0, le=6),
    available_at: str | None = Query(default=None, pattern=r"^(?:[01]\d|2[0-3]):[0-5]\d$"),
    current_user: User = Depends(require_roles("patient", "doctor")),
) -> list[DoctorDirectoryItem]:
    """List verified doctors without exposing credential numbers or email addresses."""
    enforce_user_rate_limit(
        current_user.id,
        scope="doctor_directory.search",
        max_requests=settings.doctor_directory_user_rate_limit,
        window_seconds=settings.doctor_directory_user_rate_window_seconds,
    )
    return DoctorVerificationService.list_verified_doctors(
        query=query,
        specialty=specialty,
        limit=limit,
        after_doctor_id=after_doctor_id,
        available_weekday=available_weekday,
        available_at=available_at,
    )


@router.post(
    "/doctor-verifications",
    response_model=DoctorVerificationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["doctor verification"],
)
def submit_doctor_verification(
    payload: VerificationSubmission,
    current_user: User = Depends(require_roles("doctor")),
) -> DoctorVerificationResponse:
    """Submit license details for administrator review."""
    try:
        return DoctorVerificationService.submit(current_user, payload)
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc


@router.get(
    "/doctor-verifications/me",
    response_model=DoctorVerificationResponse,
    tags=["doctor verification"],
)
def get_my_doctor_verification(
    current_user: User = Depends(require_roles("doctor")),
) -> DoctorVerificationResponse:
    """Return the signed-in doctor's latest verification request."""
    try:
        return DoctorVerificationService.get_mine(current_user.id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.get(
    "/admin/doctor-verifications",
    response_model=list[DoctorVerificationQueueItem],
    tags=["doctor verification"],
)
def list_doctor_verifications(
    status_filter: VerificationStatus | None = Query(default=None, alias="status"),
    limit: int = Query(default=50, ge=1, le=100),
    after_submitted_at: datetime | None = Query(default=None),
    after_request_id: str | None = Query(default=None, min_length=1, max_length=64),
    admin: User = Depends(require_roles("admin")),
) -> list[DoctorVerificationQueueItem]:
    """List credential requests for an administrator to review."""
    if (after_submitted_at is None) != (after_request_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="after_submitted_at and after_request_id must be provided together.",
        )
    if after_submitted_at is not None and after_submitted_at.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Cursor timestamps must include a timezone.",
        )
    return DoctorVerificationService.list_queue(
        status_filter,
        admin_id=admin.id,
        limit=limit,
        after_submitted_at=after_submitted_at,
        after_request_id=after_request_id,
    )


@router.patch(
    "/admin/doctor-verifications/{request_id}",
    response_model=DoctorVerificationResponse,
    tags=["doctor verification"],
)
def review_doctor_verification(
    request_id: str,
    payload: VerificationDecision,
    admin: User = Depends(require_roles("admin")),
) -> DoctorVerificationResponse:
    """Approve or reject a pending doctor credential request."""
    try:
        return DoctorVerificationService.review(
            request_id,
            reviewer_id=admin.id,
            decision=payload.decision,
            note=payload.note,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
