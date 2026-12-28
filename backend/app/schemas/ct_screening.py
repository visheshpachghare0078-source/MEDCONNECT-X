"""Experimental CT AI screening API contracts."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class CtModelOutput(BaseModel):
    label: str
    score: float
    flagged: bool


class CtStudyResponse(BaseModel):
    id: str
    patient_id: str
    uploaded_by_user_id: str
    content_type: str
    filename: str
    body_region: str
    size_bytes: int
    model_name: str
    model_outputs: list[CtModelOutput] | None
    analysis_status: str
    review_status: str
    status: str
    quality_warning: str | None
    radiologist_id: str | None
    verified_findings: list[str] | None
    radiologist_interpretation: str | None
    radiologist_comments: str | None
    verified_at: datetime | None
    final_report_id: str | None
    analyzed_at: datetime
    created_at: datetime


class CtFileLinkResponse(BaseModel):
    url: str
    expires_at: datetime


class CtReviewRequest(BaseModel):
    verified_findings: list[Annotated[str, Field(min_length=1, max_length=160)]] = Field(
        max_length=30
    )
    interpretation: str = Field(min_length=1, max_length=12000)
    comments: str | None = Field(default=None, max_length=4000)

    @field_validator("interpretation")
    @classmethod
    def require_nonblank_interpretation(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Interpretation cannot be blank.")
        return value
