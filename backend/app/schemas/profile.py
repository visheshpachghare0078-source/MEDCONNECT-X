"""Profile request and response schemas."""

from pydantic import BaseModel, Field


class ProfileCreate(BaseModel):
    display_name: str | None = None
    specialty: str | None = Field(default=None, max_length=255)
    bio: str | None = Field(default=None, max_length=1000)
    bio_public: bool = False
    phone_number: str | None = Field(default=None, max_length=32)


class ProfileResponse(BaseModel):
    id: str
    user_id: str
    display_name: str | None = None
    specialty: str | None = None
    bio: str | None = None
    bio_public: bool = False
    phone_number: str | None = None
    photo_url: str | None = None
