"""Contracts for doctor weekly availability and bookable slots."""

from datetime import date, datetime
from pydantic import BaseModel, Field, field_validator, model_validator


class AvailabilityBlock(BaseModel):
    weekday: int = Field(ge=0, le=6, description="Monday=0 through Sunday=6")
    starts_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    ends_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    timezone: str = Field(default="UTC", min_length=1, max_length=64)

    @model_validator(mode="after")
    def check_range(self):
        if self.starts_at >= self.ends_at:
            raise ValueError("Availability end time must be after its start time.")
        return self


class AvailabilityUpdate(BaseModel):
    blocks: list[AvailabilityBlock] = Field(max_length=70)


class AvailabilityResponse(AvailabilityBlock):
    id: str


class AppointmentSlot(BaseModel):
    starts_at: datetime
    ends_at: datetime


class DoctorFeedbackCreate(BaseModel):
    appointment_id: str = Field(min_length=1, max_length=64)
    rating: int = Field(ge=1, le=5)
    comment: str | None = Field(default=None, max_length=1000)


class DoctorFeedbackResponse(BaseModel):
    id: str
    appointment_id: str
    doctor_id: str
    rating: int
    comment: str | None
    created_at: datetime


class DoctorFeedbackSummary(BaseModel):
    doctor_id: str
    average_rating: float | None
    review_count: int
    reviews: list[DoctorFeedbackResponse]
