"""Contracts for structured data access and correction/deletion requests."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict


class PrivacyRequestCreate(BaseModel):
    request_type: Literal["access", "correction", "deletion"]


class PrivacyRequestReview(BaseModel):
    status: Literal["in_review", "completed", "declined"]


class PrivacyRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    request_type: str
    status: str
    created_at: datetime
    updated_at: datetime
    resolved_at: datetime | None


class AdminPrivacyRequestResponse(PrivacyRequestResponse):
    user_id: str
    user_email: str
    user_display_name: str | None
    reviewer_user_id: str | None

