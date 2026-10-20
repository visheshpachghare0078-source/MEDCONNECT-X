"""Persistence operations for care-connection chat messages."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy.orm import Session

from app.models.chat_message import ChatMessage


class ChatMessageRepository:
    def __init__(self, session: Session):
        self.session = session

    def list_for_connection(
        self,
        connection_id: str,
        *,
        limit: int,
        before_created_at: datetime | None = None,
        before_message_id: str | None = None,
    ) -> list[ChatMessage]:
        query = self.session.query(ChatMessage).filter(
            ChatMessage.connection_id == connection_id
        )
        if before_created_at is not None and before_message_id is not None:
            query = query.filter(
                (ChatMessage.created_at < before_created_at)
                | (
                    (ChatMessage.created_at == before_created_at)
                    & (ChatMessage.id < before_message_id)
                )
            )
        newest_first = query.order_by(
            ChatMessage.created_at.desc(), ChatMessage.id.desc()
        ).limit(limit).all()
        return list(reversed(newest_first))

    def create(self, message: ChatMessage) -> ChatMessage:
        self.session.add(message)
        self.session.commit()
        self.session.refresh(message)
        return message
