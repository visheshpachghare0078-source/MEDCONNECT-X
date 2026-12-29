"""Private medical-document upload and short-lived download-link endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, Response, UploadFile, status

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.medical_documents import (
    MedicalRecordDocumentLinkResponse,
    MedicalRecordDocumentResponse,
)
from app.services.errors import (
    InvalidMedicalDocumentError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)
from app.services.medical_document_service import MedicalDocumentService

router = APIRouter()


@router.post(
    "/medical-records/{medical_record_id}/documents",
    response_model=MedicalRecordDocumentResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["medical records"],
)
def upload_medical_document(
    medical_record_id: str,
    file: UploadFile = File(...),
    patient: User = Depends(require_roles("patient", "doctor")),
) -> MedicalRecordDocumentResponse:
    enforce_user_rate_limit(
        patient.id,
        scope="medical_record.document_upload",
        max_requests=settings.medical_document_upload_user_rate_limit,
        window_seconds=settings.medical_document_upload_user_rate_window_seconds,
    )
    try:
        content = file.file.read(settings.medical_document_max_bytes + 1)
        return MedicalDocumentService.upload(
            patient,
            medical_record_id=medical_record_id,
            content_type=file.content_type,
            content=content,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MedicalDocumentTooLargeError as exc:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)) from exc
    except InvalidMedicalDocumentError as exc:
        raise HTTPException(status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)) from exc
    except MedicalDocumentMalwareDetectedError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is temporarily unavailable.",
        ) from exc
    finally:
        file.file.close()


@router.get(
    "/medical-records/{medical_record_id}/documents",
    response_model=list[MedicalRecordDocumentResponse],
    tags=["medical records"],
)
def list_medical_documents(
    medical_record_id: str,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> list[MedicalRecordDocumentResponse]:
    try:
        return MedicalDocumentService.list_for_record(
            actor,
            medical_record_id=medical_record_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc


@router.post(
    "/medical-records/{medical_record_id}/documents/{document_id}/download-link",
    response_model=MedicalRecordDocumentLinkResponse,
    tags=["medical records"],
)
def create_medical_document_download_link(
    medical_record_id: str,
    document_id: str,
    response: Response,
    actor: User = Depends(require_roles("patient", "doctor")),
) -> MedicalRecordDocumentLinkResponse:
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    enforce_user_rate_limit(
        actor.id,
        scope="medical_record.document_download_link",
        max_requests=settings.medical_document_link_user_rate_limit,
        window_seconds=settings.medical_document_link_user_rate_window_seconds,
    )
    try:
        return MedicalDocumentService.create_download_link(
            actor,
            medical_record_id=medical_record_id,
            document_id=document_id,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private document storage is temporarily unavailable.",
        ) from exc
