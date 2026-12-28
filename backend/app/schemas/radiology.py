"""Pydantic schemas for radiology technicians, X-ray screening, and verified reports."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field


class TechnicianCreateRequest(BaseModel):
    """Admin payload to register a radiology technician account."""

    email: str = Field(min_length=5, max_length=320)
    full_name: str = Field(min_length=2, max_length=255)
    password: str = Field(min_length=8, max_length=128)
    mobile_number: str = Field(min_length=6, max_length=32)
    qualification: str = Field(min_length=2, max_length=255)
    diagnostic_centre: str = Field(min_length=2, max_length=255)
    reviewer_note: str | None = Field(default=None, max_length=1000)


class TechnicianVerificationRequest(BaseModel):
    """Admin payload to approve or reject a technician profile."""

    status: Literal["approved", "rejected"]
    reviewer_note: str | None = Field(default=None, max_length=1000)


class TechnicianActivationRequest(BaseModel):
    """Admin payload to activate or deactivate a technician account."""

    is_active: bool


class TechnicianProfileResponse(BaseModel):
    """Technician profile combined with user account status."""

    user_id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    mobile_number: str
    qualification: str
    diagnostic_centre: str
    certification_document_key: str | None = None
    verification_status: str
    reviewer_note: str | None = None
    verified_at: datetime | None = None
    created_at: datetime


class TechnicianConnectionCreateRequest(BaseModel):
    """Payload to initiate a doctor-technician connection."""

    technician_id: str | None = Field(default=None, max_length=64)
    doctor_id: str | None = Field(default=None, max_length=64)


class TechnicianConnectionActionRequest(BaseModel):
    """Payload to accept, reject, or disconnect a doctor-technician connection."""

    action: Literal["accept", "reject", "disconnect"]


class DoctorTechnicianConnectionResponse(BaseModel):
    """Doctor-technician connection status with counterpart details."""

    id: str
    doctor_id: str
    doctor_name: str
    technician_id: str
    technician_name: str
    technician_diagnostic_centre: str
    technician_qualification: str
    initiated_by: str
    status: str
    created_at: datetime
    responded_at: datetime | None = None


class RadiologyCaseAuthRequest(BaseModel):
    """Doctor payload authorizing a connected technician for a specific patient scan."""

    technician_id: str = Field(min_length=1, max_length=64)
    patient_id: str = Field(min_length=1, max_length=64)
    scan_type: Literal["chest_xray", "ct", "mri", "ecg"] = "chest_xray"


class RadiologyCaseAuthResponse(BaseModel):
    """Case-scoped patient authorization for a technician."""

    id: str
    doctor_id: str
    technician_id: str
    patient_id: str
    patient_name: str
    scan_type: str
    active: bool
    created_at: datetime


class RadiologyScreeningFinding(BaseModel):
    """Single experimental AI screening label and score."""

    label: str
    score: float
    flagged: bool


class RadiologyScreeningOutput(BaseModel):
    """Structured experimental AI chest X-ray screening summary."""

    model_name: str
    model_license: str
    experimental: bool = True
    localization_supported: bool = False
    localization_method: str | None = None
    highlighted_image_base64: str | None = None
    highlighted_region_image_base64: str | None = None
    status: str
    message: str
    findings: list[RadiologyScreeningFinding] = Field(default_factory=list)


class RadiologyReportRequest(BaseModel):
    """Radiologist verification and final report submission."""

    confirmed_findings: list[str] = Field(default_factory=list)
    interpretation: str = Field(min_length=3, max_length=5000)
    comments: str | None = Field(default=None, max_length=2000)


class RadiologyReportResponse(BaseModel):
    """Verified radiologist final report."""

    id: str
    submission_id: str
    radiologist_id: str
    radiologist_name: str
    confirmed_findings: list[str] = Field(default_factory=list)
    interpretation: str
    comments: str | None = None
    is_verified: bool
    verified_at: datetime


class RadiologySubmissionResponse(BaseModel):
    """Unified radiology submission item for patient, technician, and radiologist inbox."""

    id: str
    patient_id: str
    patient_name: str
    assigned_radiologist_id: str
    assigned_radiologist_name: str
    uploaded_by_user_id: str
    uploaded_by_name: str
    upload_source: Literal["patient", "technician"]
    upload_source_label: str
    scan_type: str
    scan_date: date
    notes: str | None = None
    content_type: str
    size_bytes: int
    verification_status: str
    ai_status: str
    ai_screening: RadiologyScreeningOutput | None = None
    ai_message: str | None = None
    review_status: str
    duplicate_warning: bool = False
    duplicate_submission_ids: list[str] = Field(default_factory=list)
    image_download_url: str | None = None
    report: RadiologyReportResponse | None = None
    created_at: datetime


class RadiologyImagingCapability(BaseModel):
    """Extensibility descriptor for supported vs future medical imaging modalities."""

    modality: str
    supported: bool
    status: str
    notes: str


class RadiologyOverviewOption(BaseModel):
    """Simple option item for dropdowns (radiologists, authorized patients)."""

    id: str
    full_name: str
    subtitle: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
