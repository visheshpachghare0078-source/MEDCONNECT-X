"""Appointment request and response contracts."""

from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator


AppointmentStatus = Literal["pending", "confirmed", "declined", "cancelled"]


class AppointmentCreate(BaseModel):
    connection_id: str = Field(min_length=1, max_length=64)
    starts_at: datetime
    ends_at: datetime
    reason: str | None = Field(default=None, max_length=500)

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone_and_normalize(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Appointment times must include a timezone.")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_interval(self) -> "AppointmentCreate":
        if self.starts_at <= datetime.now(timezone.utc):
            raise ValueError("Appointment start time must be in the future.")
        duration = self.ends_at - self.starts_at
        if duration.total_seconds() <= 0:
            raise ValueError("Appointment end time must be after its start time.")
        if duration.total_seconds() > 8 * 60 * 60:
            raise ValueError("Appointments cannot be longer than 8 hours.")
        return self


class AppointmentDecision(BaseModel):
    decision: Literal["confirmed", "declined"]


class AppointmentRescheduleCreate(BaseModel):
    starts_at: datetime
    ends_at: datetime

    @field_validator("starts_at", "ends_at")
    @classmethod
    def require_timezone_and_normalize(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("Appointment times must include a timezone.")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def validate_interval(self) -> "AppointmentRescheduleCreate":
        if self.starts_at <= datetime.now(timezone.utc):
            raise ValueError("Appointment start time must be in the future.")
        duration = self.ends_at - self.starts_at
        if duration.total_seconds() <= 0 or duration.total_seconds() > 8 * 60 * 60:
            raise ValueError("Choose a valid appointment duration of up to 8 hours.")
        return self


class AppointmentRescheduleDecision(BaseModel):
    decision: Literal["accepted", "declined"]


class AppointmentResponse(BaseModel):
    id: str
    connection_id: str
    patient_id: str
    patient_name: str
    doctor_id: str
    doctor_name: str
    specialty: str
    starts_at: datetime
    ends_at: datetime
    reason: str | None = None
    status: AppointmentStatus
    created_at: datetime
    responded_at: datetime | None = None
    cancelled_at: datetime | None = None
    proposed_starts_at: datetime | None = None
    proposed_ends_at: datetime | None = None
    reschedule_requested_by_user_id: str | None = None
    schedule_version: int = 0
    priority_level: Literal["urgent", "high", "normal"] = "normal"
    priority_score: int = 0
    priority_reason: str | None = None
