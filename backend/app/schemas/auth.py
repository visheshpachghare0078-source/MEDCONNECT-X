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
    mfa_code: str | None = Field(default=None, pattern=r"^\d{6}$")


class UserResponse(BaseModel):
    id: str
    email: str
    full_name: str | None = None
    role: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserResponse


class PasswordResetRequest(BaseModel):
    email: str = Field(..., min_length=5, max_length=255)


class PasswordResetConfirm(BaseModel):
    token: str = Field(..., min_length=32, max_length=128)
    new_password: str = Field(..., min_length=12, max_length=128)


class PasswordResetRequestResponse(BaseModel):
    message: str
