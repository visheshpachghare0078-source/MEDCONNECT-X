"""Contracts for structured data access and correction/deletion requests."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PrivacyRequestCreate(BaseModel):
    request_type: Literal["access", "correction", "deletion"]
    description: str | None = Field(default=None, max_length=500)


class PrivacyRequestReview(BaseModel):
    status: Literal["in_review", "completed", "declined"]


class PrivacyRequestFulfil(BaseModel):
    """Admin payload to trigger actual fulfilment of an accepted request."""

    action: Literal["generate_export", "fulfil_deletion", "fulfil_correction"]
    admin_notes: str | None = Field(default=None, max_length=500)


class PrivacyRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    request_type: str
    status: str
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None
    export_completed_at: datetime | None = None
    description: str | None = None
    admin_notes: str | None = None


class AdminPrivacyRequestResponse(PrivacyRequestResponse):
    user_id: str
    user_email: str
    user_display_name: str | None
    reviewer_user_id: str | None


class DataExportResponse(BaseModel):
    """A portable JSON representation of a user's data for an access request."""

    generated_at: datetime
    user_id: str
    profile: dict
    xray_studies: list[dict]
    medical_records: list[dict]
    prescriptions: list[dict]
    appointments: list[dict]
    connections: list[dict]
    privacy_requests: list[dict]

