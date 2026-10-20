"""Administrator-only read access to audit metadata."""

from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.core.config import settings
from app.core.deps import require_roles
from app.core.rate_limit import enforce_user_rate_limit
from app.models.user import User
from app.schemas.audit_events import AuditEventResponse
from app.services.audit_service import AuditService

router = APIRouter()


@router.get(
    "/admin/audit-events",
    response_model=list[AuditEventResponse],
    tags=["audit"],
)
def list_audit_events(
    limit: int = Query(default=100, ge=1, le=500),
    actor_user_id: str | None = Query(default=None, max_length=64),
    action: str | None = Query(default=None, max_length=80),
    resource_type: str | None = Query(default=None, max_length=80),
    occurred_after: datetime | None = Query(default=None),
    occurred_before: datetime | None = Query(default=None),
    before_occurred_at: datetime | None = Query(default=None),
    before_event_id: str | None = Query(default=None, max_length=64),
    admin: User = Depends(require_roles("admin")),
) -> list[AuditEventResponse]:
    """List recent audit metadata; event payloads never contain clinical content."""
    enforce_user_rate_limit(
        admin.id,
        scope="admin.audit_feed_read",
        max_requests=settings.admin_audit_user_rate_limit,
        window_seconds=settings.admin_audit_user_rate_window_seconds,
    )
    for name, value in (
        ("occurred_after", occurred_after),
        ("occurred_before", occurred_before),
        ("before_occurred_at", before_occurred_at),
    ):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail=f"{name} must include a timezone.",
            )
    if occurred_after is not None and occurred_before is not None:
        if occurred_after > occurred_before:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="occurred_after must be earlier than or equal to occurred_before.",
            )
    if (before_occurred_at is None) != (before_event_id is None):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="before_occurred_at and before_event_id must be provided together.",
        )

    AuditService.record_feed_read(actor_user_id=admin.id)
    return AuditService.list_events(
        limit=limit,
        actor_user_id=actor_user_id,
        action=action,
        resource_type=resource_type,
        occurred_after=occurred_after,
        occurred_before=occurred_before,
        before_occurred_at=before_occurred_at,
        before_event_id=before_event_id,
    )
