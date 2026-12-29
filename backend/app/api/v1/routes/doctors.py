"""Verified doctor discovery and credential review endpoints."""

from datetime import datetime

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.verification import (
    DoctorDirectoryItem,
    DoctorVerificationQueueItem,
    DoctorVerificationResponse,
    VerificationDecision,
    VerificationDocumentLinkResponse,
    VerificationStatus,
    VerificationSubmission,
)
from app.services.doctor_verification_service import DoctorVerificationService
from app.services.errors import (
    ConflictError,
    InvalidMedicalDocumentError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)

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
    region: str | None = Query(
        default=None,
        max_length=128,
        description="Filter verified doctors by region (e.g. Maharashtra, Pune, India).",
    ),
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
        region=region,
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


@router.post(
    "/doctor-verifications/with-document",
    response_model=DoctorVerificationResponse,
    status_code=status.HTTP_201_CREATED,
    tags=["doctor verification"],
)
def submit_doctor_verification_with_document(
    specialty: str = Form(..., min_length=1, max_length=255),
    license_number: str = Form(..., min_length=1, max_length=128),
    issuing_region: str = Form(..., min_length=1, max_length=128),
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("doctor")),
) -> DoctorVerificationResponse:
    """Submit professional details and the required license proof together."""
    enforce_user_rate_limit(
        current_user.id,
        scope="doctor_verification.document_upload",
        max_requests=settings.medical_document_upload_user_rate_limit,
        window_seconds=settings.medical_document_upload_user_rate_window_seconds,
    )
    try:
        values = (specialty.strip(), license_number.strip(), issuing_region.strip())
        if not all(values):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="Complete all credential fields before submitting.",
            )
        payload = VerificationSubmission(
            specialty=values[0],
            license_number=values[1],
            issuing_region=values[2],
        )
        content = file.file.read(settings.medical_document_max_bytes + 1)
        return DoctorVerificationService.submit_with_document(
            current_user,
            payload,
            content_type=file.content_type,
            content=content,
        )
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except MedicalDocumentTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)
        ) from exc
    except InvalidMedicalDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc
    except MedicalDocumentMalwareDetectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private verification-document storage is temporarily unavailable.",
        ) from exc
    finally:
        file.file.close()


@router.post(
    "/doctor-verifications/me/document",
    response_model=DoctorVerificationResponse,
    tags=["doctor verification"],
)
def attach_doctor_verification_document(
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("doctor")),
) -> DoctorVerificationResponse:
    """Attach proof to a pending request created before document uploads were added."""
    enforce_user_rate_limit(
        current_user.id,
        scope="doctor_verification.document_upload",
        max_requests=settings.medical_document_upload_user_rate_limit,
        window_seconds=settings.medical_document_upload_user_rate_window_seconds,
    )
    try:
        content = file.file.read(settings.medical_document_max_bytes + 1)
        return DoctorVerificationService.attach_document(
            current_user,
            content_type=file.content_type,
            content=content,
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ConflictError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    except MedicalDocumentTooLargeError as exc:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail=str(exc)
        ) from exc
    except InvalidMedicalDocumentError as exc:
        raise HTTPException(
            status_code=status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, detail=str(exc)
        ) from exc
    except MedicalDocumentMalwareDetectedError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        ) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private verification-document storage is temporarily unavailable.",
        ) from exc
    finally:
        file.file.close()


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
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="after_submitted_at and after_request_id must be provided together.",
        )
    if after_submitted_at is not None and after_submitted_at.tzinfo is None:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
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


@router.post(
    "/admin/doctor-verifications/{request_id}/document-link",
    response_model=VerificationDocumentLinkResponse,
    tags=["doctor verification"],
)
def create_doctor_verification_document_link(
    request_id: str,
    response: Response,
    admin: User = Depends(require_roles("admin")),
) -> VerificationDocumentLinkResponse:
    """Issue a short-lived private link for an authorized reviewer."""
    response.headers["Cache-Control"] = "no-store, private"
    response.headers["Pragma"] = "no-cache"
    enforce_user_rate_limit(
        admin.id,
        scope="doctor_verification.document_link",
        max_requests=settings.medical_document_link_user_rate_limit,
        window_seconds=settings.medical_document_link_user_rate_window_seconds,
    )
    try:
        return DoctorVerificationService.create_document_link(
            request_id, admin_id=admin.id
        )
    except ResourceNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except MedicalDocumentStorageError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Private verification-document storage is temporarily unavailable.",
        ) from exc
