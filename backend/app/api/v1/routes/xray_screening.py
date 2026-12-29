"""Authenticated endpoints for the experimental chest X-ray screening workflow."""

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile, status

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.xray_screening import (
    XrayHighlightResponse,
    XrayImageLinkResponse,
    XrayReviewRequest,
    XrayStudyResponse,
)
from app.services.errors import (
    ConflictError,
    InvalidXrayImageError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    ResourceNotFoundError,
    XrayScreeningDisabledError,
)
from app.services.xray_screening_service import XrayScreeningService

router = APIRouter()


@router.post(
    "/xray-screening/studies",
    response_model=XrayStudyResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["experimental X-ray screening"],
)
def upload_xray_study(
    patient_id: str = Form(..., min_length=1, max_length=64),
    file: UploadFile = File(...),
    actor: User = Depends(require_roles("patient", "doctor")),
) -> XrayStudyResponse:
    enforce_user_rate_limit(
        actor.id,
        scope="xray_screening.upload",
        max_requests=settings.xray_screening_upload_user_rate_limit,
        window_seconds=settings.xray_screening_upload_user_rate_window_seconds,
    )
    try:
        content = file.file.read(settings.xray_screening_max_bytes + 1)
        if len(content) > settings.xray_screening_max_bytes:
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail="Image exceeds the configured size limit.",
            )
        return XrayScreeningService.create_study(
            actor,
            patient_id=patient_id,
            content_type=file.content_type,
            content=content,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except InvalidXrayImageError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except MedicalDocumentMalwareDetectedError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private X-ray storage or required safety scanning is unavailable.",
        ) from exc
    finally:
        file.file.close()


@router.get(
    "/xray-screening/studies",
    response_model=list[XrayStudyResponse],
    tags=["experimental X-ray screening"],
)
def list_xray_studies(
    response: Response,
    patient_id: str | None = Query(default=None, min_length=1, max_length=64),
    limit: int = Query(default=50, ge=1, le=100),
    actor: User = Depends(require_roles("patient", "doctor")),
) -> list[XrayStudyResponse]:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return XrayScreeningService.list_studies(
            actor,
            patient_id=patient_id,
            limit=limit,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get(
    "/xray-screening/studies/{study_id}",
    response_model=XrayStudyResponse,
    tags=["experimental X-ray screening"],
)
def get_xray_study(
    study_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> XrayStudyResponse:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return XrayScreeningService.get_study(actor, study_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc


@router.get(
    "/xray-screening/studies/{study_id}/highlight",
    response_model=XrayHighlightResponse,
    tags=["experimental X-ray screening"],
)
def get_xray_study_highlight(
    study_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> XrayHighlightResponse:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return XrayScreeningService.get_study_highlight(actor, study_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private X-ray storage is temporarily unavailable.",
        ) from exc


@router.post(
    "/xray-screening/studies/{study_id}/image-link",
    response_model=XrayImageLinkResponse,
    tags=["experimental X-ray screening"],
)
def create_xray_image_link(
    study_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> XrayImageLinkResponse:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    enforce_user_rate_limit(
        actor.id,
        scope="xray_screening.image_link",
        max_requests=settings.medical_document_link_user_rate_limit,
        window_seconds=settings.medical_document_link_user_rate_window_seconds,
    )
    try:
        return XrayScreeningService.create_image_link(actor, study_id)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private X-ray storage is temporarily unavailable.",
        ) from exc


@router.post(
    "/xray-screening/studies/{study_id}/review",
    response_model=XrayStudyResponse,
    tags=["experimental X-ray screening"],
)
def review_xray_study(
    study_id: str,
    payload: XrayReviewRequest,
    response: Response,
    doctor: User = Depends(require_roles("doctor")),
) -> XrayStudyResponse:
    response.headers["Cache-Control"] = "no-store, private"
    try:
        return XrayScreeningService.review_study(doctor, study_id, payload)
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except XrayScreeningDisabledError as exc:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)) from exc

