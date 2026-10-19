"""Persistence operations for care-connection chat messages."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.models.chat_message import ChatMessage


class ChatMessageRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_connection(self, connection_id: str, *, limit: int) -> list[ChatMessage]:
        newest_first = (
            self.session.query(ChatMessage)
            .filter(ChatMessage.connection_id == connection_id)
            .order_by(ChatMessage.created_at.desc(), ChatMessage.id.desc())
            .limit(limit)
            .all()
        )
        return list(reversed(newest_first))

    def create(self, message: ChatMessage) -> ChatMessage:
        self.session.add(message)
        self.session.commit()
        self.session.refresh(message)
        return message
