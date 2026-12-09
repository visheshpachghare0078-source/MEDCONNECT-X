"""Chat request and response contracts."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator, model_validator


class ChatMessageCreate(BaseModel):
    body: str | None = Field(default=None, max_length=4000)
    attachment_document_id: str | None = Field(default=None, min_length=1, max_length=64)

    @field_validator("body")
    @classmethod
    def strip_and_require_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        return value or None

    @model_validator(mode="after")
    def require_body_or_attachment(self) -> "ChatMessageCreate":
        if self.body is None and self.attachment_document_id is None:
            raise ValueError("Provide a message or a medical document attachment.")
        return self


class ChatMessageResponse(BaseModel):
    id: str
    connection_id: str
    sender_id: str
    sender_name: str
    body: str | None
    created_at: datetime
    read_at: datetime | None = None
    attachment_document_id: str | None = None
    attachment_medical_record_id: str | None = None
    attachment_content_type: str | None = None
    attachment_record_title: str | None = None
    attachment_size_bytes: int | None = None
    is_audio_message: bool = False
    audio_duration_seconds: int | None = None
    audio_content_type: str | None = None


class ChatAttachmentOption(BaseModel):
    document_id: str
    medical_record_id: str
    record_title: str
    content_type: str
    size_bytes: int
    created_at: datetime


class ChatReadResponse(BaseModel):
    updated_count: int
