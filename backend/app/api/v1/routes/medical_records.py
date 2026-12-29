"""Patient-owned medical record endpoints."""

from datetime import date, datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.deps import require_roles
from app.models.user import User
from app.schemas.medical_records import MedicalRecordCreate, MedicalRecordResponse, VisitSummaryCreate
from app.services.errors import ConflictError, ResourceNotFoundError
from app.services.medical_record_service import MedicalRecordService

router = APIRouter()


@router.post(
    "/connections/{connection_id}/visit-summaries",
    response_model=MedicalRecordResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["medical records"],
)
def create_visit_summary(
    connection_id: str,
    payload: VisitSummaryCreate,
    doctor: User = Depends(require_roles("doctor")),
) -> MedicalRecordResponse:
    try:
        return MedicalRecordService.create_visit_summary(doctor, connection_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get(
    "/medical-records",
    response_model=list[MedicalRecordResponse],
    tags=["medical records"],
)
def list_patient_records(
    limit: int = Query(default=50, ge=1, le=100),
    before_recorded_on: date | None = None,
    before_created_at: datetime | None = None,
    before_record_id: str | None = None,
    patient: User = Depends(require_roles("patient")),
) -> list[MedicalRecordResponse]:
    _validate_cursor(before_recorded_on, before_created_at, before_record_id)
    return MedicalRecordService.list_for_patient(
        patient,
        limit=limit,
        before_recorded_on=before_recorded_on,
        before_created_at=before_created_at,
        before_record_id=before_record_id,
    )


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
    limit: int = Query(default=50, ge=1, le=100),
    before_recorded_on: date | None = None,
    before_created_at: datetime | None = None,
    before_record_id: str | None = None,
    doctor: User = Depends(require_roles("doctor")),
) -> list[MedicalRecordResponse]:
    _validate_cursor(before_recorded_on, before_created_at, before_record_id)
    try:
        return MedicalRecordService.list_for_connection(
            doctor,
            connection_id,
            limit=limit,
            before_recorded_on=before_recorded_on,
            before_created_at=before_created_at,
            before_record_id=before_record_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


def _validate_cursor(
    recorded_on: date | None,
    created_at: datetime | None,
    record_id: str | None,
) -> None:
    supplied = (recorded_on is not None, created_at is not None, record_id is not None)
    if any(supplied) and not all(supplied):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                "before_recorded_on, before_created_at, and before_record_id "
                "must be provided together."
            ),
        )
