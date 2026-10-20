"""Write and query privacy-minimized audit events."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.audit_event import AuditEvent
from app.schemas.audit_events import AuditEventResponse


class AuditService:
    @staticmethod
    def record(
        session: Session,
        *,
        actor_user_id: str | None,
        action: str,
        resource_type: str,
        resource_id: str | None = None,
    ) -> AuditEvent:
        """Stage an event in the caller's transaction; never store request content."""
        event = AuditEvent(
            id=str(uuid4()),
            actor_user_id=actor_user_id,
            action=action,
            resource_type=resource_type,
            resource_id=resource_id,
        )
        session.add(event)
        return event

    @classmethod
    def record_feed_read(cls, *, actor_user_id: str) -> None:
        """Record administrator access to the audit feed without copying filters."""
        init_db()
        with SessionLocal() as session:
            cls.record(
                session,
                actor_user_id=actor_user_id,
                action="audit_event.collection_read",
                resource_type="audit_event_collection",
            )
            session.commit()

    @staticmethod
    def list_events(
        *,
        limit: int,
        actor_user_id: str | None = None,
        action: str | None = None,
        resource_type: str | None = None,
        occurred_after: datetime | None = None,
        occurred_before: datetime | None = None,
        before_occurred_at: datetime | None = None,
        before_event_id: str | None = None,
    ) -> list[AuditEventResponse]:
        init_db()
        with SessionLocal() as session:
            query = session.query(AuditEvent)
            if actor_user_id:
                query = query.filter(AuditEvent.actor_user_id == actor_user_id)
            if action:
                query = query.filter(AuditEvent.action == action)
            if resource_type:
                query = query.filter(AuditEvent.resource_type == resource_type)
            if occurred_after is not None:
                query = query.filter(AuditEvent.occurred_at >= occurred_after)
            if occurred_before is not None:
                query = query.filter(AuditEvent.occurred_at <= occurred_before)
            if before_occurred_at is not None and before_event_id is not None:
                query = query.filter(
                    or_(
                        AuditEvent.occurred_at < before_occurred_at,
                        and_(
                            AuditEvent.occurred_at == before_occurred_at,
                            AuditEvent.id < before_event_id,
                        ),
                    )
                )
            events = (
                query.order_by(AuditEvent.occurred_at.desc(), AuditEvent.id.desc())
                .limit(limit)
                .all()
            )
            return [
                AuditEventResponse(
                    id=event.id,
                    actor_user_id=event.actor_user_id,
                    action=event.action,
                    resource_type=event.resource_type,
                    resource_id=event.resource_id,
                    occurred_at=AuditService._utc(event.occurred_at),
                )
                for event in events
            ]

    @staticmethod
    def _utc(value: datetime) -> datetime:
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)
