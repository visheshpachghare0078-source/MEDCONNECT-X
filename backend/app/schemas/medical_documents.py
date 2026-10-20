"""Public API contracts for private medical-record documents."""

from datetime import datetime

from pydantic import BaseModel


class MedicalRecordDocumentResponse(BaseModel):
    id: str
    medical_record_id: str
    content_type: str
    size_bytes: int
    created_at: datetime


class MedicalRecordDocumentLinkResponse(BaseModel):
    url: str
    expires_at: datetime
