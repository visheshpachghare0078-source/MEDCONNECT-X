"""Authenticated endpoints for the experimental CT AI screening workflow."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.ct_screening import (
    CtFileLinkResponse,
    CtReviewRequest,
    CtStudyResponse,
)
from app.services.ct_screening_service import CtScreeningService
from app.services.errors import (
    ConflictError,
    CtScreeningDisabledError,
    InvalidCtVolumeError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    ResourceNotFoundError,
)

router = APIRouter()


@router.post(
    "/ct-screening/studies",
    response_model=CtStudyResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["experimental CT screening"],
)
def upload_ct_study(
    patient_id: str = Form(..., min_length=1, max_length=64),
    body_region: str = Form(default="chest", min_length=1, max_length=64),
    file: UploadFile = File(...),
    actor: User = Depends(require_roles("patient", "doctor")),
) -> CtStudyResponse:
    enforce_user_rate_limit(
        actor.id,
        scope="ct_screening.upload",
        max_requests=settings.ct_screening_upload_user_rate_limit,
        window_seconds=settings.ct_screening_upload_user_rate_window_seconds,
    )
    try:
        content = file.file.read(settings.ct_screening_max_bytes + 1)
        if len(content) > settings.ct_screening_max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="CT file exceeds the configured size limit.",
            )
        return CtScreeningService.create_study(
            actor,
            patient_id=patient_id,
            filename=file.filename or "ct-study",
            content_type=file.content_type,
            content=content,
            body_region=body_region,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidCtVolumeError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except CtScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except MedicalDocumentMalwareDetectedError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private CT storage or required safety scanning is unavailable.",
        ) from exc
    finally:
        file.file.close()


@router.get(
    "/ct-screening/studies",
    response_model=list[CtStudyResponse],
    tags=["experimental CT screening"],
)
def list_ct_studies(
    response: Response,
    patient_id: str | None = Query(default=None, min_length=1, max_length=64),
    limit: int = Query(default=50, ge=1, le=100),
    actor: User = Depends(require_roles("patient", "doctor")),
) -> list[CtStudyResponse]:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return CtScreeningService.list_studies(
            actor,
            patient_id=patient_id,
            limit=limit,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CtScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get(
    "/ct-screening/studies/{study_id}",
    response_model=CtStudyResponse,
    tags=["experimental CT screening"],
)
def get_ct_study(
    study_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> CtStudyResponse:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return CtScreeningService.get_study(actor, study_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CtScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.post(
    "/ct-screening/studies/{study_id}/file-link",
    response_model=CtFileLinkResponse,
    tags=["experimental CT screening"],
)
def create_ct_file_link(
    study_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> CtFileLinkResponse:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    enforce_user_rate_limit(
        actor.id,
        scope="ct_screening.file_link",
        max_requests=settings.medical_document_link_user_rate_limit,
        window_seconds=settings.medical_document_link_user_rate_window_seconds,
    )
    try:
        return CtScreeningService.create_file_link(actor, study_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except CtScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private CT storage is temporarily unavailable.",
        ) from exc


@router.post(
    "/ct-screening/studies/{study_id}/review",
    response_model=CtStudyResponse,
    tags=["experimental CT screening"],
)
def review_ct_study(
    study_id: str,
    payload: CtReviewRequest,
    response: Response,
    doctor: User = Depends(require_roles("doctor")),
) -> CtStudyResponse:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return CtScreeningService.review_study(doctor, study_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except CtScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
