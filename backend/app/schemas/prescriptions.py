"""Request and response contracts for doctor-authored prescriptions."""

from datetime import date, datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class PrescriptionCreate(BaseModel):
    medication_name: str = Field(min_length=1, max_length=160)
    dosage: str = Field(min_length=1, max_length=120)
    route: str = Field(min_length=1, max_length=80)
    frequency: str = Field(min_length=1, max_length=120)
    start_date: date
    end_date: date | None = None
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
        if self.end_date is not None and self.end_date < self.start_date:
            raise ValueError("End date cannot be before the start date.")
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
    instructions: str | None
    created_at: datetime
