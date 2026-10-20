"""Use cases for text chat between accepted care-connection participants."""

from __future__ import annotations

from datetime import datetime, timezone
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.revoked_access_token import RevokedAccessToken
from app.models.user import User
from app.repositories.chat_message_repository import ChatMessageRepository
from app.schemas.chat import ChatMessageResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError
from app.services.notification_service import NotificationService


class ChatService:
    @classmethod
    def require_active_participant(
        cls,
        user_id: str,
        connection_id: str,
        token_id: str,
        token_expires_at: int,
        token_version: int,
    ) -> None:
        """Recheck authorization for long-lived realtime subscriptions."""
        init_db()
        with SessionLocal() as session:
            user = session.get(User, user_id)
            if (
                datetime.now(timezone.utc).timestamp() >= token_expires_at
                or session.get(RevokedAccessToken, token_id) is not None
                or user is None
                or user.auth_token_version != token_version
            ):
                raise ResourceNotFoundError("Active care connection not found.")
            cls._require_active_participant(session, user_id, connection_id)

    @classmethod
    def list_messages(
        cls,
        user: User,
        connection_id: str,
        *,
        limit: int,
        before_created_at: datetime | None = None,
        before_message_id: str | None = None,
    ) -> list[ChatMessageResponse]:
        init_db()
        with SessionLocal() as session:
            cls._require_active_participant(session, user.id, connection_id)
            messages = ChatMessageRepository(session).list_for_connection(
                connection_id,
                limit=limit,
                before_created_at=before_created_at,
                before_message_id=before_message_id,
            )
            return [cls._response(session, message) for message in messages]

    @classmethod
    def send_message(
        cls,
        user: User,
        connection_id: str,
        body: str,
    ) -> ChatMessageResponse:
        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_participant(session, user.id, connection_id)
            message = ChatMessage(
                id=str(uuid4()),
                connection_id=connection_id,
                sender_id=user.id,
                body=body,
            )
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="chat.message_sent",
                resource_type="chat_message",
                resource_id=message.id,
            )
            message = ChatMessageRepository(session).create(message)
            response = cls._response(session, message)
            recipient_id = (
                connection.doctor_id
                if user.id == connection.patient_id
                else connection.patient_id
            )

        NotificationService.send_to_user(
            recipient_id,
            title="New care-team message",
            body="You have a new message.",
            event="chat_message",
        )
        return response

    @staticmethod
    def _require_active_participant(
        session: Session,
        user_id: str,
        connection_id: str,
    ) -> CareConnection:
        connection = session.get(CareConnection, connection_id)
        if (
            connection is None
            or connection.status != "accepted"
            or user_id not in {connection.patient_id, connection.doctor_id}
        ):
            # Do not reveal whether another user's connection exists.
            raise ResourceNotFoundError("Active care connection not found.")
        return connection

    @classmethod
    def _response(cls, session: Session, message: ChatMessage) -> ChatMessageResponse:
        sender = session.get(User, message.sender_id)
        if sender is None:
            raise ResourceNotFoundError("Message sender not found.")
        created_at = message.created_at
        if created_at.tzinfo is None:
            created_at = created_at.replace(tzinfo=timezone.utc)
        return ChatMessageResponse(
            id=message.id,
            connection_id=message.connection_id,
            sender_id=message.sender_id,
            sender_name=sender.full_name or ("Doctor" if sender.role == "doctor" else "Patient"),
            body=message.body,
            created_at=created_at.astimezone(timezone.utc),
        )
