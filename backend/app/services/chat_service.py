"""Use cases for text chat between accepted care-connection participants."""

from __future__ import annotations

import base64
from datetime import datetime, timezone
import json
from uuid import uuid4

from sqlalchemy.orm import Session

from app.db.session import SessionLocal, init_db
from app.models.care_connection import CareConnection
from app.models.chat_message import ChatMessage
from app.models.medical_record import MedicalRecord
from app.models.medical_record_document import MedicalRecordDocument
from app.models.revoked_access_token import RevokedAccessToken
from app.models.user import User
from app.repositories.chat_message_repository import ChatMessageRepository
from app.schemas.chat import ChatAttachmentOption, ChatMessageResponse
from app.services.audit_service import AuditService
from app.services.errors import ResourceNotFoundError
from app.services.notification_service import NotificationService

AUDIO_MESSAGE_PREFIX = "__AUDIO_MSG__:"
MAX_AUDIO_MESSAGE_BYTES = 2 * 1024 * 1024
ALLOWED_AUDIO_CONTENT_TYPES = {
    "audio/mpeg",
    "audio/mp3",
    "audio/mp4",
    "audio/m4a",
    "audio/x-m4a",
    "audio/wav",
    "audio/x-wav",
    "audio/aac",
    "audio/ogg",
    "audio/webm",
}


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
        body: str | None,
        attachment_document_id: str | None = None,
    ) -> ChatMessageResponse:
        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_participant(session, user.id, connection_id)
            document = None
            if attachment_document_id:
                document = (
                    session.query(MedicalRecordDocument)
                    .join(MedicalRecord, MedicalRecord.id == MedicalRecordDocument.medical_record_id)
                    .filter(
                        MedicalRecordDocument.id == attachment_document_id,
                        MedicalRecord.patient_id == connection.patient_id,
                        (MedicalRecordDocument.expires_at.is_(None) | (MedicalRecordDocument.expires_at > datetime.now(timezone.utc))),
                    ).one_or_none()
                )
                if document is None:
                    raise ResourceNotFoundError("Available medical document not found.")
            message = ChatMessage(
                id=str(uuid4()),
                connection_id=connection_id,
                sender_id=user.id,
                body=body or "",
                attachment_document_id=attachment_document_id,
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

    @classmethod
    def send_audio_message(
        cls,
        user: User,
        connection_id: str,
        *,
        content: bytes,
        content_type: str | None,
        duration_seconds: int | None = None,
    ) -> ChatMessageResponse:
        """Validate, store, and notify an audio voice message in a care connection."""
        normalized_type = (content_type or "").split(";")[0].strip().lower()
        if normalized_type not in ALLOWED_AUDIO_CONTENT_TYPES:
            raise ValueError("Unsupported audio format. Use MP3, M4A, WAV, AAC, OGG, or WebM.")
        if not content:
            raise ValueError("Audio message file is empty.")
        if len(content) > MAX_AUDIO_MESSAGE_BYTES:
            raise ValueError("Audio message exceeds the 2 MiB size limit.")

        payload = json.dumps(
            {
                "content_type": normalized_type,
                "duration_seconds": duration_seconds,
                "data": base64.b64encode(content).decode("ascii"),
            }
        )

        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_participant(session, user.id, connection_id)
            message = ChatMessage(
                id=str(uuid4()),
                connection_id=connection_id,
                sender_id=user.id,
                body=f"{AUDIO_MESSAGE_PREFIX}{payload}",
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
            title="New care-team voice message",
            body="You have a new voice message.",
            event="chat_message",
        )
        return response

    @classmethod
    def get_audio_message(
        cls,
        user: User,
        connection_id: str,
        message_id: str,
    ) -> tuple[bytes, str]:
        """Return raw audio bytes and MIME type for an authorized connection participant."""
        init_db()
        with SessionLocal() as session:
            cls._require_active_participant(session, user.id, connection_id)
            message = session.get(ChatMessage, message_id)
            if (
                message is None
                or message.connection_id != connection_id
                or not (message.body or "").startswith(AUDIO_MESSAGE_PREFIX)
            ):
                raise ResourceNotFoundError("Audio message not found.")
            raw_json = message.body[len(AUDIO_MESSAGE_PREFIX) :]
            parsed = json.loads(raw_json)
            audio_bytes = base64.b64decode(parsed["data"])
            return audio_bytes, parsed["content_type"]

    @classmethod
    def audit_audio_transcription_request(
        cls,
        user: User,
        connection_id: str,
        message_id: str,
    ) -> None:
        """Record a metadata-only audit event before audio leaves the service."""
        init_db()
        with SessionLocal() as session:
            cls._require_active_participant(session, user.id, connection_id)
            message = session.get(ChatMessage, message_id)
            if (
                message is None
                or message.connection_id != connection_id
                or not (message.body or "").startswith(AUDIO_MESSAGE_PREFIX)
            ):
                raise ResourceNotFoundError("Audio message not found.")
            connection = session.get(CareConnection, connection_id)
            if connection is None or message.sender_id != connection.patient_id:
                raise ResourceNotFoundError("Patient voice message not found.")
            AuditService.record(
                session,
                actor_user_id=user.id,
                action="chat.audio_transcription_requested",
                resource_type="chat_message",
                resource_id=message.id,
            )
            session.commit()

    @classmethod
    def list_attachable_documents(cls, user: User, connection_id: str) -> list[ChatAttachmentOption]:
        init_db()
        with SessionLocal() as session:
            connection = cls._require_active_participant(session, user.id, connection_id)
            rows = (
                session.query(MedicalRecordDocument, MedicalRecord)
                .join(MedicalRecord, MedicalRecord.id == MedicalRecordDocument.medical_record_id)
                .filter(
                    MedicalRecord.patient_id == connection.patient_id,
                    (MedicalRecordDocument.expires_at.is_(None) | (MedicalRecordDocument.expires_at > datetime.now(timezone.utc))),
                )
                .order_by(MedicalRecordDocument.created_at.desc())
                .limit(100).all()
            )
            return [ChatAttachmentOption(
                document_id=doc.id, medical_record_id=record.id, record_title=record.title,
                content_type=doc.content_type, size_bytes=doc.size_bytes,
                created_at=cls._utc(doc.created_at),
            ) for doc, record in rows]

    @classmethod
    def mark_read(cls, user: User, connection_id: str) -> int:
        init_db()
        with SessionLocal() as session:
            cls._require_active_participant(session, user.id, connection_id)
            now = datetime.now(timezone.utc)
            count = session.query(ChatMessage).filter(
                ChatMessage.connection_id == connection_id,
                ChatMessage.sender_id != user.id,
                ChatMessage.read_at.is_(None),
            ).update({ChatMessage.read_at: now}, synchronize_session=False)
            if count:
                AuditService.record(session, actor_user_id=user.id, action="chat.messages_read", resource_type="care_connection", resource_id=connection_id)
            session.commit()
            return count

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
        doc = (
            session.get(MedicalRecordDocument, message.attachment_document_id)
            if message.attachment_document_id
            else None
        )
        rec = (
            session.get(MedicalRecord, doc.medical_record_id)
            if doc and doc.medical_record_id
            else None
        )
        raw_body = message.body or ""
        is_audio = False
        audio_duration: int | None = None
        audio_type: str | None = None
        display_body: str | None = raw_body or None
        if raw_body.startswith(AUDIO_MESSAGE_PREFIX):
            is_audio = True
            try:
                parsed_audio = json.loads(raw_body[len(AUDIO_MESSAGE_PREFIX) :])
                audio_duration = parsed_audio.get("duration_seconds")
                audio_type = parsed_audio.get("content_type")
            except (ValueError, TypeError):
                pass
            if audio_duration is not None:
                mins, secs = divmod(int(audio_duration), 60)
                display_body = f"Voice message ({mins}:{secs:02d})"
            else:
                display_body = "Voice message"

        return ChatMessageResponse(
            id=message.id,
            connection_id=message.connection_id,
            sender_id=message.sender_id,
            sender_name=sender.full_name or ("Doctor" if sender.role == "doctor" else "Patient"),
            body=display_body,
            created_at=created_at.astimezone(timezone.utc),
            read_at=cls._utc(message.read_at) if message.read_at else None,
            attachment_document_id=message.attachment_document_id,
            attachment_medical_record_id=doc.medical_record_id if doc else None,
            attachment_content_type=doc.content_type if doc else None,
            attachment_record_title=rec.title if rec else None,
            attachment_size_bytes=doc.size_bytes if doc else None,
            is_audio_message=is_audio,
            audio_duration_seconds=audio_duration,
            audio_content_type=audio_type,
        )

    @staticmethod
    def _utc(value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)
