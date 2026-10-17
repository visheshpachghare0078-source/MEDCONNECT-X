"""Patient and doctor connection request contracts."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator


ConnectionStatus = Literal["pending", "accepted", "rejected", "revoked"]


class ConnectionRequestCreate(BaseModel):
    doctor_id: str = Field(min_length=1, max_length=64)

    @field_validator("doctor_id")
    @classmethod
    def strip_doctor_id(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Doctor ID cannot be blank.")
        return value


class ConnectionDecision(BaseModel):
    decision: Literal["accepted", "rejected"]


class ConnectionResponse(BaseModel):
    id: str
    patient_id: str
    patient_name: str
    doctor_id: str
    doctor_name: str
    specialty: str
    status: ConnectionStatus
    requested_at: datetime
    responded_at: datetime | None = None
    revoked_at: datetime | None = None
    closed_by_user_id: str | None = None
