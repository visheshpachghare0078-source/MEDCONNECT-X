"""Doctor verification request and response contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field


VerificationStatus = Literal["pending", "approved", "rejected"]


class VerificationSubmission(BaseModel):
    specialty: str = Field(min_length=1, max_length=255)
    license_number: str = Field(min_length=1, max_length=128)
    issuing_region: str = Field(min_length=1, max_length=128)


class VerificationDecision(BaseModel):
    decision: Literal["approved", "rejected"]
    note: str | None = Field(default=None, max_length=1000)


class DoctorVerificationResponse(BaseModel):
    id: str
    doctor_id: str
    specialty: str
    license_number: str
    issuing_region: str
    status: VerificationStatus
    submitted_at: datetime
    reviewed_at: datetime | None = None
    reviewer_note: str | None = None


class DoctorVerificationQueueItem(DoctorVerificationResponse):
    doctor_name: str
    doctor_email: str


class DoctorDirectoryItem(BaseModel):
    doctor_id: str
    name: str
    specialty: str
