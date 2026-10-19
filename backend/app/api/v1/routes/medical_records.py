"""Patient-owned medical record endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.medical_records import MedicalRecordCreate, MedicalRecordResponse
from app.services.errors import ResourceNotFoundError
from app.services.medical_record_service import MedicalRecordService

router = APIRouter()


@router.get(
    "/medical-records",
    response_model=list[MedicalRecordResponse],
    tags=["medical records"],
)
def list_patient_records(
    patient: User = Depends(require_roles("patient")),
) -> list[MedicalRecordResponse]:
    return MedicalRecordService.list_for_patient(patient)


@router.post(
    "/medical-records",
    response_model=MedicalRecordResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["medical records"],
)
def create_patient_record(
    payload: MedicalRecordCreate,
    patient: User = Depends(require_roles("patient")),
) -> MedicalRecordResponse:
    return MedicalRecordService.create(patient, payload)


@router.get(
    "/connections/{connection_id}/medical-records",
    response_model=list[MedicalRecordResponse],
    tags=["medical records"],
)
def list_connected_patient_records(
    connection_id: str,
    doctor: User = Depends(require_roles("doctor")),
) -> list[MedicalRecordResponse]:
    try:
        return MedicalRecordService.list_for_connection(doctor, connection_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
