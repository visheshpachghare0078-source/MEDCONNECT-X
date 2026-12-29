"""Experimental chest X-ray screening API contracts."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, field_validator


class XrayModelOutput(BaseModel):
    label: str
    score: float
    flagged: bool


class XrayStudyResponse(BaseModel):
    id: str
    patient_id: str
    uploaded_by_user_id: str
    content_type: str
    size_bytes: int
    model_name: str
    model_outputs: list[XrayModelOutput] | None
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


class XrayImageLinkResponse(BaseModel):
    url: str
    expires_at: datetime


class XrayHighlightResponse(BaseModel):
    study_id: str
    localization_supported: bool = False
    localization_method: str | None = None
    target_label: str | None = None
    highlighted_image_base64: str | None = None
    highlighted_region_image_base64: str | None = None


class XrayReviewRequest(BaseModel):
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
