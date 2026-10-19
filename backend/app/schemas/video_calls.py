"""Contracts for appointment video-call sessions."""

from datetime import datetime

from pydantic import BaseModel, HttpUrl


class VideoCallSessionResponse(BaseModel):
    url: HttpUrl
    token: str
    expires_at: datetime
