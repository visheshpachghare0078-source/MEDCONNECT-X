"""Push notification device registration contracts."""

from pydantic import BaseModel, Field


class DeviceTokenRequest(BaseModel):
    token: str = Field(min_length=1, max_length=4096)


class DeviceTokenResponse(BaseModel):
    registered: bool | None = None
    removed: bool | None = None
