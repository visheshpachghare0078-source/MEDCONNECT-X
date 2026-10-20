"""Prescription endpoints for patients and connected doctors."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.prescriptions import PrescriptionCreate, PrescriptionResponse
from app.services.errors import ResourceNotFoundError
from app.services.prescription_service import PrescriptionService

router = APIRouter()


@router.get("/prescriptions", response_model=list[PrescriptionResponse], tags=["prescriptions"])
def list_my_prescriptions(
    patient: User = Depends(require_roles("patient")),
) -> list[PrescriptionResponse]:
    """List the signed-in patient's prescription history."""
    return PrescriptionService.list_for_patient(patient)


@router.get(
    "/connections/{connection_id}/prescriptions",
    response_model=list[PrescriptionResponse],
    tags=["prescriptions"],
)
def list_connection_prescriptions(
    connection_id: str,
    doctor: User = Depends(require_roles("doctor")),
) -> list[PrescriptionResponse]:
    """List prescriptions created for a patient's active care connection."""
    try:
        return PrescriptionService.list_for_connection(doctor, connection_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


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
