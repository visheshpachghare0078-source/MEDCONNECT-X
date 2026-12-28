"""Request and response contracts for doctor-authored prescriptions."""

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from pydantic import BaseModel, Field, field_validator, model_validator


class PrescriptionCreate(BaseModel):
    medication_name: str = Field(min_length=1, max_length=160)
    dosage: str = Field(min_length=1, max_length=120)
    route: str = Field(min_length=1, max_length=80)
    frequency: str = Field(min_length=1, max_length=120)
    start_date: date
    end_date: date | None = None
    duration_days: int | None = Field(default=None, ge=1, le=365)
    reminder_time: str | None = Field(default=None, pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    reminder_timezone: str | None = Field(default="Asia/Kolkata", max_length=64)
    instructions: str | None = Field(default=None, max_length=2000)

    @field_validator("medication_name", "dosage", "route", "frequency")
    @classmethod
    def strip_and_require_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("This field cannot be blank.")
        return value

    @field_validator("instructions")
    @classmethod
    def strip_optional_instructions(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def validate_date_range(self) -> "PrescriptionCreate":
        if self.end_date is None and self.duration_days is not None:
            self.end_date = self.start_date + timedelta(days=self.duration_days - 1)
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("End date cannot be before the start date.")
        if self.reminder_time and self.reminder_timezone:
            try:
                ZoneInfo(self.reminder_timezone)
            except ZoneInfoNotFoundError as exc:
                raise ValueError("reminder_timezone must be a valid IANA timezone.") from exc
        return self


class PrescriptionResponse(BaseModel):
    id: str
    connection_id: str
    patient_id: str
    patient_name: str
    doctor_id: str
    doctor_name: str
    medication_name: str
    dosage: str
    route: str
    frequency: str
    start_date: date
    end_date: date | None
    duration_days: int | None = None
    reminder_time: str | None = None
    reminder_timezone: str | None = None
    instructions: str | None
    created_at: datetime


class PrescriptionReminderResponse(BaseModel):
    id: str
    prescription_id: str
    medication_name: str
    dosage: str
    reminder_date: date
    scheduled_for: datetime
    sent_at: datetime | None = None
