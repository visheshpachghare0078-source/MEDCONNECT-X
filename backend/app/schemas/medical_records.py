"""Request and response contracts for patient medical records."""

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


MedicalRecordCategory = Literal[
    "visit_summary",
    "lab_result",
    "prescription",
    "imaging",
    "other",
]


class MedicalRecordCreate(BaseModel):
    title: str = Field(min_length=1, max_length=160)
    category: MedicalRecordCategory
    # Older mobile builds omit this field. Default those requests to today so
    # record saving remains compatible while new builds send the report date.
    recorded_on: date = Field(default_factory=date.today)
    notes: str | None = Field(default=None, max_length=4000)


class VisitSummaryCreate(BaseModel):
    appointment_id: str = Field(min_length=1, max_length=64)
    title: str = Field(min_length=1, max_length=160)
    notes: str = Field(min_length=1, max_length=4000)

    @field_validator("title")
    @classmethod
    def strip_and_require_title(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("A record title is required.")
        return value

    @field_validator("notes")
    @classmethod
    def strip_optional_notes(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None


class MedicalRecordResponse(BaseModel):
    id: str
    patient_id: str
    title: str
    category: MedicalRecordCategory
    recorded_on: date
    notes: str | None
    created_at: datetime
    created_by_user_id: str | None = None
