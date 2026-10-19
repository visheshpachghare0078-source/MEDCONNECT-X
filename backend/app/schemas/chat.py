"""Chat request and response contracts."""

from datetime import datetime

from pydantic import BaseModel, Field, field_validator


class ChatMessageCreate(BaseModel):
    body: str = Field(min_length=1, max_length=4000)

    @field_validator("body")
    @classmethod
    def strip_and_require_text(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Message cannot be blank.")
        return value


class ChatMessageResponse(BaseModel):
    id: str
    connection_id: str
    sender_id: str
    sender_name: str
    body: str
    created_at: datetime
