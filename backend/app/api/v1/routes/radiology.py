"""API routes for radiology technicians, X-ray screening, and verified reports."""

from __future__ import annotations

from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, UploadFile, status

from app.ai.radiology_screening import supported_imaging_capabilities
from app.core.deps import require_roles
from app.models.user import User
from app.schemas.radiology import (
    DoctorTechnicianConnectionResponse,
    RadiologyCaseAuthRequest,
    RadiologyCaseAuthResponse,
    RadiologyImagingCapability,
    RadiologyOverviewOption,
    RadiologyReportRequest,
    RadiologySubmissionResponse,
    TechnicianActivationRequest,
    TechnicianConnectionActionRequest,
    TechnicianConnectionCreateRequest,
    TechnicianCreateRequest,
    TechnicianProfileResponse,
    TechnicianVerificationRequest,
)
from app.services.errors import (
    ConflictError,
    InvalidMedicalDocumentError,
    InvalidXrayImageError,
    MedicalDocumentMalwareDetectedError,
    MedicalDocumentStorageError,
    MedicalDocumentTooLargeError,
    ResourceNotFoundError,
)
from app.services.radiology_service import RadiologyService

router = APIRouter(tags=["radiology"])


def _handle_domain_error(exc: Exception) -> HTTPException:
    if isinstance(exc, ResourceNotFoundError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, ConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    if isinstance(exc, (InvalidMedicalDocumentError, InvalidXrayImageError)):
        return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    if isinstance(exc, MedicalDocumentTooLargeError):
        return HTTPException(status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail=str(exc))
    if isinstance(exc, MedicalDocumentMalwareDetectedError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    if isinstance(exc, MedicalDocumentStorageError):
        return HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc))
    return HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))


# --- Admin: Manage Radiology Technicians ---


@router.get("/admin/radiology-technicians", response_model=list[TechnicianProfileResponse])
def admin_list_technicians(
    verification_status: str | None = Query(default=None),
    query: str | None = Query(default=None),
    _admin: User = Depends(require_roles("admin")),
) -> list[TechnicianProfileResponse]:
    return RadiologyService.list_technicians(
        verification_status=verification_status, query=query
    )


@router.post(
    "/admin/radiology-technicians",
    response_model=TechnicianProfileResponse,
    status_code=status.HTTP_201_CREATED,
)
def admin_create_technician(
    payload: TechnicianCreateRequest,
    admin_user: User = Depends(require_roles("admin")),
) -> TechnicianProfileResponse:
    try:
        return RadiologyService.create_technician(admin_user=admin_user, payload=payload)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/admin/radiology-technicians/{user_id}/certification",
    response_model=TechnicianProfileResponse,
)
async def admin_upload_technician_certification(
    user_id: str,
    file: Annotated[UploadFile, File(...)],
    admin_user: User = Depends(require_roles("admin")),
) -> TechnicianProfileResponse:
    content = await file.read()
    try:
        return RadiologyService.upload_technician_certification(
            admin_user=admin_user,
            technician_user_id=user_id,
            filename=file.filename or "certification",
            content_type=file.content_type,
            content=content,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/admin/radiology-technicians/{user_id}/certification-url")
def admin_get_technician_certification_url(
    user_id: str,
    _admin: User = Depends(require_roles("admin")),
) -> dict[str, str]:
    try:
        return {"download_url": RadiologyService.get_certification_download_url(technician_user_id=user_id)}
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/admin/radiology-technicians/{user_id}/verify",
    response_model=TechnicianProfileResponse,
)
def admin_verify_technician(
    user_id: str,
    payload: TechnicianVerificationRequest,
    admin_user: User = Depends(require_roles("admin")),
) -> TechnicianProfileResponse:
    try:
        return RadiologyService.verify_technician(
            admin_user=admin_user, technician_user_id=user_id, payload=payload
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.patch(
    "/admin/radiology-technicians/{user_id}/status",
    response_model=TechnicianProfileResponse,
)
def admin_set_technician_activation(
    user_id: str,
    payload: TechnicianActivationRequest,
    admin_user: User = Depends(require_roles("admin")),
) -> TechnicianProfileResponse:
    try:
        return RadiologyService.set_technician_activation(
            admin_user=admin_user, technician_user_id=user_id, payload=payload
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


# --- Doctor & Technician Connections + Case Authorizations ---


@router.get("/radiology/capabilities", response_model=list[RadiologyImagingCapability])
def get_imaging_capabilities(
    _user: User = Depends(require_roles("patient", "doctor", "radiology_technician", "admin")),
) -> list[RadiologyImagingCapability]:
    return [RadiologyImagingCapability(**item) for item in supported_imaging_capabilities()]


@router.get("/radiology/doctors", response_model=list[RadiologyOverviewOption])
def list_approved_radiologists(
    _user: User = Depends(require_roles("patient", "radiology_technician")),
) -> list[RadiologyOverviewOption]:
    return RadiologyService.list_approved_doctors()


@router.get("/radiology/technicians", response_model=list[TechnicianProfileResponse])
def search_verified_technicians(
    query: str | None = Query(default=None),
    _doctor: User = Depends(require_roles("doctor")),
) -> list[TechnicianProfileResponse]:
    return RadiologyService.search_verified_technicians(query=query)


@router.get("/radiology/connections", response_model=list[DoctorTechnicianConnectionResponse])
def list_technician_connections(
    user: User = Depends(require_roles("doctor", "radiology_technician")),
) -> list[DoctorTechnicianConnectionResponse]:
    return RadiologyService.list_connections(actor=user)


@router.post(
    "/radiology/connections",
    response_model=DoctorTechnicianConnectionResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_technician_connection(
    payload: TechnicianConnectionCreateRequest,
    user: User = Depends(require_roles("doctor", "radiology_technician")),
) -> DoctorTechnicianConnectionResponse:
    try:
        return RadiologyService.create_connection(
            actor=user, doctor_id=payload.doctor_id, technician_id=payload.technician_id
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/radiology/connections/{connection_id}/action",
    response_model=DoctorTechnicianConnectionResponse,
)
def act_on_technician_connection(
    connection_id: str,
    payload: TechnicianConnectionActionRequest,
    user: User = Depends(require_roles("doctor", "radiology_technician")),
) -> DoctorTechnicianConnectionResponse:
    try:
        return RadiologyService.act_on_connection(
            actor=user, connection_id=connection_id, action=payload.action
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/radiology/case-authorizations",
    response_model=RadiologyCaseAuthResponse,
    status_code=status.HTTP_201_CREATED,
)
def authorize_technician_case(
    payload: RadiologyCaseAuthRequest,
    doctor: User = Depends(require_roles("doctor")),
) -> RadiologyCaseAuthResponse:
    try:
        return RadiologyService.authorize_case(
            doctor=doctor,
            technician_id=payload.technician_id,
            patient_id=payload.patient_id,
            scan_type=payload.scan_type,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/radiology/case-authorizations", response_model=list[RadiologyCaseAuthResponse])
def list_case_authorizations(
    user: User = Depends(require_roles("doctor", "radiology_technician")),
) -> list[RadiologyCaseAuthResponse]:
    return RadiologyService.list_case_authorizations(actor=user)


@router.delete(
    "/radiology/case-authorizations/{auth_id}", status_code=status.HTTP_204_NO_CONTENT
)
def revoke_case_authorization(
    auth_id: str,
    doctor: User = Depends(require_roles("doctor")),
) -> None:
    try:
        RadiologyService.revoke_case_authorization(doctor=doctor, auth_id=auth_id)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


# --- X-ray Submissions, Inbox, & Radiologist Verification ---


@router.post(
    "/radiology/submissions",
    response_model=RadiologySubmissionResponse,
    status_code=status.HTTP_201_CREATED,
)
async def submit_radiology_scan(
    file: Annotated[UploadFile, File(...)],
    assigned_radiologist_id: Annotated[str, Form(...)],
    scan_date: Annotated[date, Form(...)],
    scan_type: Annotated[str, Form()] = "chest_xray",
    patient_id: Annotated[str | None, Form()] = None,
    notes: Annotated[str | None, Form()] = None,
    user: User = Depends(require_roles("patient", "radiology_technician")),
) -> RadiologySubmissionResponse:
    content = await file.read()
    try:
        return RadiologyService.submit_xray(
            actor=user,
            assigned_radiologist_id=assigned_radiologist_id,
            scan_date=scan_date,
            scan_type=scan_type,
            patient_id=patient_id,
            notes=notes,
            filename=file.filename or "xray.png",
            content_type=file.content_type,
            content=content,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.get("/radiology/submissions", response_model=list[RadiologySubmissionResponse])
def list_radiology_submissions(
    patient_id: str | None = Query(default=None),
    upload_source: str | None = Query(default=None),
    review_status: str | None = Query(default=None),
    scan_date_from: date | None = Query(default=None),
    scan_date_to: date | None = Query(default=None),
    user: User = Depends(require_roles("patient", "doctor", "radiology_technician")),
) -> list[RadiologySubmissionResponse]:
    try:
        return RadiologyService.list_submissions(
            actor=user,
            patient_id=patient_id,
            upload_source=upload_source,
            review_status=review_status,
            scan_date_from=scan_date_from,
            scan_date_to=scan_date_to,
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.get(
    "/radiology/submissions/{submission_id}", response_model=RadiologySubmissionResponse
)
def get_radiology_submission(
    submission_id: str,
    user: User = Depends(require_roles("patient", "doctor", "radiology_technician")),
) -> RadiologySubmissionResponse:
    try:
        return RadiologyService.get_submission_detail(actor=user, submission_id=submission_id)
    except Exception as exc:
        raise _handle_domain_error(exc) from exc


@router.post(
    "/radiology/submissions/{submission_id}/report",
    response_model=RadiologySubmissionResponse,
)
def verify_and_submit_radiology_report(
    submission_id: str,
    payload: RadiologyReportRequest,
    doctor: User = Depends(require_roles("doctor")),
) -> RadiologySubmissionResponse:
    try:
        return RadiologyService.verify_and_submit_report(
            doctor=doctor, submission_id=submission_id, payload=payload
        )
    except Exception as exc:
        raise _handle_domain_error(exc) from exc
