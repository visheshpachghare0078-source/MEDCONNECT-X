"""User display and notification preference contracts."""

from typing import Literal

from pydantic import BaseModel


class UserPreferencesUpdate(BaseModel):
    locale: Literal["en", "hi", "mr"] = "en"
    large_text: bool = False
    high_contrast: bool = False
    appointment_reminders_enabled: bool = True
    message_notifications_enabled: bool = True
    push_notifications_enabled: bool = True


class UserPreferencesResponse(UserPreferencesUpdate):
    user_id: str
