"""Persist minimal data-rights requests and audit their state transitions."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy import and_, or_, select

from app.db.session import SessionLocal, init_db
from app.models.privacy_request import PrivacyRequest
from app.models.user import User
from app.schemas.privacy_requests import DataExportResponse, PrivacyRequestResponse
from app.services.audit_service import AuditService


class PrivacyRequestService:
    @staticmethod
    def create(*, user_id: str, request_type: str, description: str | None = None) -> PrivacyRequestResponse:
        init_db()
        cleaned_description = description.strip() if description else None
        if not cleaned_description:
            cleaned_description = None
        with SessionLocal() as session:
            request = PrivacyRequest(
                id=str(uuid4()),
                user_id=user_id,
                request_type=request_type,
                description=cleaned_description,
            )
            session.add(request)
            AuditService.record(
                session,
                actor_user_id=user_id,
                action="privacy_request.created",
                resource_type="privacy_request",
                resource_id=request.id,
            )
            session.commit()
            session.refresh(request)
            return PrivacyRequestResponse.model_validate(request)

    @staticmethod
    def list_for_user(*, user_id: str) -> list[PrivacyRequestResponse]:
        init_db()
        with SessionLocal() as session:
            rows = session.scalars(
                select(PrivacyRequest)
                .where(PrivacyRequest.user_id == user_id)
                .order_by(PrivacyRequest.created_at.desc(), PrivacyRequest.id.desc())
                .limit(100)
            ).all()
            return [PrivacyRequestResponse.model_validate(row) for row in rows]

    @staticmethod
    def get_export_for_user(*, user_id: str, request_id: str) -> DataExportResponse:
        """Return the data export for a completed access request owned by the user.

        Raises LookupError if the request does not exist or has not been exported yet.
        Raises PermissionError if the request belongs to another user.
        """
        from app.services.privacy_fulfillment_service import _collect_export  # avoid circular

        init_db()
        with SessionLocal() as session:
            request = session.scalar(
                select(PrivacyRequest).where(PrivacyRequest.id == request_id)
            )
            if request is None:
                raise LookupError("Privacy request not found.")
            if request.user_id != user_id:
                raise PermissionError("You can only access your own requests.")
            if request.request_type != "access":
                raise LookupError("This request does not have an associated data export.")
            if request.export_completed_at is None:
                raise LookupError(
                    "The export has not been generated yet. Check back after your request is completed."
                )
            AuditService.record(
                session,
                actor_user_id=user_id,
                action="privacy_request.export_downloaded",
                resource_type="privacy_request",
                resource_id=request_id,
            )
            export = _collect_export(session, user_id)
            session.commit()
            return export

    @staticmethod
    def list_for_admin(
        *,
        status_filter: str | None,
        limit: int,
        after_created_at: datetime | None = None,
        after_request_id: str | None = None,
    ) -> list[dict[str, object]]:
        init_db()
        with SessionLocal() as session:
            query = select(PrivacyRequest, User.email, User.full_name).join(
                User, User.id == PrivacyRequest.user_id
            )
            if status_filter:
                query = query.where(PrivacyRequest.status == status_filter)
            else:
                query = query.where(PrivacyRequest.status.in_(("received", "in_review")))
            if (after_created_at is None) != (after_request_id is None):
                raise ValueError("Privacy request pagination cursor must be complete.")
            if after_created_at is not None and after_request_id is not None:
                query = query.where(
                    or_(
                        PrivacyRequest.created_at > after_created_at,
                        and_(
                            PrivacyRequest.created_at == after_created_at,
                            PrivacyRequest.id > after_request_id,
                        ),
                    )
                )
            rows = session.execute(
                query.order_by(
                    PrivacyRequest.created_at.asc(), PrivacyRequest.id.asc()
                ).limit(limit)
            ).all()
            return [
                {
                    "id": request.id,
                    "user_id": request.user_id,
                    "user_email": email,
                    "user_display_name": full_name,
                    "request_type": request.request_type,
                    "status": request.status,
                    "created_at": _as_utc(request.created_at),
                    "updated_at": _as_utc(request.updated_at),
                    "resolved_at": _as_utc(request.resolved_at),
                    "reviewer_user_id": request.reviewer_user_id,
                    "export_completed_at": request.export_completed_at,
                    "description": request.description,
                    "admin_notes": request.admin_notes,
                }
                for request, email, full_name in rows
            ]

    @staticmethod
    def review(*, request_id: str, reviewer_user_id: str, next_status: str) -> PrivacyRequestResponse | None:
        init_db()
        with SessionLocal() as session:
            request = session.scalar(
                select(PrivacyRequest)
                .where(PrivacyRequest.id == request_id)
                .with_for_update()
            )
            if request is None:
                return None
            allowed_transitions = {
                "received": {"in_review"},
                "in_review": {"completed", "declined"},
            }
            if next_status not in allowed_transitions.get(request.status, set()):
                raise ValueError("The requested status transition is not allowed.")
            now = datetime.now(timezone.utc)
            request.status = next_status
            request.updated_at = now
            request.resolved_at = now if next_status in {"completed", "declined"} else None
            request.reviewer_user_id = reviewer_user_id
            AuditService.record(
                session,
                actor_user_id=reviewer_user_id,
                action=f"privacy_request.{next_status}",
                resource_type="privacy_request",
                resource_id=request.id,
            )
            session.commit()
            session.refresh(request)
            return PrivacyRequestResponse.model_validate(request)

def _as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)

