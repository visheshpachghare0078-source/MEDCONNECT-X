"""Prescription endpoints for patients and connected doctors."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.prescriptions import (
    PrescriptionCreate,
    PrescriptionReminderResponse,
    PrescriptionResponse,
)
from app.services.errors import ResourceNotFoundError
from app.services.prescription_service import PrescriptionService

router = APIRouter()


@router.get("/prescriptions", response_model=list[PrescriptionResponse], tags=["prescriptions"])
def list_my_prescriptions(
    limit: int = Query(default=50, ge=1, le=100),
    before_created_at: datetime | None = Query(default=None),
    before_prescription_id: str | None = Query(default=None, min_length=1, max_length=64),
    patient: User = Depends(require_roles("patient")),
) -> list[PrescriptionResponse]:
    """List the signed-in patient's prescription history."""
    _validate_cursor(before_created_at, before_prescription_id)
    return PrescriptionService.list_for_patient(
        patient,
        limit=limit,
        before_created_at=before_created_at,
        before_prescription_id=before_prescription_id,
    )


@router.get(
    "/prescriptions/reminders",
    response_model=list[PrescriptionReminderResponse],
    tags=["prescriptions"],
)
def list_my_prescription_reminders(
    limit: int = Query(default=100, ge=1, le=200),
    patient: User = Depends(require_roles("patient")),
) -> list[PrescriptionReminderResponse]:
    """List scheduled daily medication reminders for the signed-in patient."""
    return PrescriptionService.list_reminders_for_patient(patient, limit=limit)


@router.get(
    "/connections/{connection_id}/prescriptions",
    response_model=list[PrescriptionResponse],
    tags=["prescriptions"],
)
def list_connection_prescriptions(
    connection_id: str,
    limit: int = Query(default=50, ge=1, le=100),
    before_created_at: datetime | None = Query(default=None),
    before_prescription_id: str | None = Query(default=None, min_length=1, max_length=64),
    doctor: User = Depends(require_roles("doctor")),
) -> list[PrescriptionResponse]:
    """List prescriptions created for a patient's active care connection."""
    try:
        _validate_cursor(before_created_at, before_prescription_id)
        return PrescriptionService.list_for_connection(
            doctor,
            connection_id,
            limit=limit,
            before_created_at=before_created_at,
            before_prescription_id=before_prescription_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _validate_cursor(timestamp: datetime | None, prescription_id: str | None) -> None:
    if (timestamp is None) != (prescription_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="before_created_at and before_prescription_id must be provided together.",
        )
    if timestamp is not None and timestamp.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Cursor timestamps must include a timezone.",
        )


@router.post(
    "/connections/{connection_id}/prescriptions",
    response_model=PrescriptionResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["prescriptions"],
)
def create_connection_prescription(
    connection_id: str,
    payload: PrescriptionCreate,
    doctor: User = Depends(require_roles("doctor")),
) -> PrescriptionResponse:
    """Record a doctor's medication instructions for an active patient connection."""
    try:
        return PrescriptionService.create_for_connection(doctor, connection_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
