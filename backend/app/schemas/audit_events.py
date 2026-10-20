"""Read-only response contract for audit events."""

from datetime import datetime

from pydantic import BaseModel


class AuditEventResponse(BaseModel):
    id: str
    actor_user_id: str | None
    action: str
    resource_type: str
    resource_id: str | None
    occurred_at: datetime
