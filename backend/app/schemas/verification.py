"""Doctor verification request and response contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


VerificationStatus = Literal["pending", "approved", "rejected"]


class VerificationSubmission(BaseModel):
    specialty: str = Field(min_length=1, max_length=255)
    license_number: str = Field(min_length=1, max_length=128)
    issuing_region: str = Field(min_length=1, max_length=128)

    @field_validator("specialty", "license_number", "issuing_region")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value


class VerificationDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class DoctorVerificationResponse(BaseModel):
    id: str
    doctor_id: str
    specialty: str
    license_number: str
    issuing_region: str
    has_verification_document: bool = False
    status: VerificationStatus
    submitted_at: datetime
    reviewed_at: datetime | None = None
    reviewer_note: str | None = None


class DoctorVerificationQueueItem(DoctorVerificationResponse):
    doctor_name: str
    doctor_email: str


class VerificationDocumentLinkResponse(BaseModel):
    url: str
    expires_at: datetime


class DoctorDirectoryItem(BaseModel):
    doctor_id: str
    name: str
    specialty: str
    bio: str | None = None
    photo_url: str | None = None
    average_rating: float | None = None
    review_count: int = 0
