"""Contracts for appointment video-call sessions."""

from datetime import datetime

from pydantic import BaseModel


class VideoCallSessionResponse(BaseModel):
    call_id: str
    # ZEGOCLOUD uses a provider-specific room URI rather than an HTTPS URL.
    url: str
    token: str
    expires_at: datetime
