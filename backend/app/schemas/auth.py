"""Authentication-related schemas."""

from typing import Literal

from pydantic import BaseModel, Field


class UserCreate(BaseModel):
    email: str
    password: str = Field(..., min_length=8)
    full_name: str | None = None
    role: Literal["patient", "doctor"] = "patient"


class LoginRequest(BaseModel):
    email: str
    password: str = Field(..., min_length=8)


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str | None = None
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse
