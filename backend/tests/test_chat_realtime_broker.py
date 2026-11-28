import asyncio
import pytest
from app.services.chat_realtime import (
    ChatRealtimeManager,
    InMemoryChatBroker,
    RedisChatBroker,
)


class MockWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed = False
        self.close_code: int | None = None

    async def send_json(self, message: dict) -> None:
        self.sent.append(message)

    async def close(self, code: int = 1000) -> None:
        self.closed = True
        self.close_code = code


@pytest.mark.anyio
async def test_in_memory_chat_broker_delivers_locally(monkeypatch):
    manager = ChatRealtimeManager()
    broker = InMemoryChatBroker(manager)
    manager.set_broker(broker)

    socket = MockWebSocket()
    connection_id = "test-conn-123"

    # Mock ChatService.require_active_participant to succeed
    from app.services.chat_service import ChatService

    monkeypatch.setattr(
        ChatService,
        "require_active_participant",
        lambda *args, **kwargs: None,
    )

    await manager.subscribe(
        connection_id=connection_id,
        user_id="user-1",
        token_id="jti-1",
        token_expires_at=9999999999,
        token_version=1,
        socket=socket,  # type: ignore
    )

    test_message = {"id": "msg-1", "body": "Hello world", "connection_id": connection_id}
    await manager.publish(connection_id, test_message)

    assert len(socket.sent) == 1
    assert socket.sent[0]["body"] == "Hello world"

    await manager.unsubscribe(connection_id, socket)  # type: ignore


@pytest.mark.anyio
async def test_redis_chat_broker_graceful_fallback_without_redis(monkeypatch):
    manager = ChatRealtimeManager()
    # Provide a dummy redis url; RedisChatBroker should gracefully handle failure and deliver locally
    broker = RedisChatBroker(manager, "redis://invalid-host:6379/0")
    manager.set_broker(broker)

    socket = MockWebSocket()
    connection_id = "test-conn-456"

    from app.services.chat_service import ChatService

    monkeypatch.setattr(
        ChatService,
        "require_active_participant",
        lambda *args, **kwargs: None,
    )

    await manager.subscribe(
        connection_id=connection_id,
        user_id="user-2",
        token_id="jti-2",
        token_expires_at=9999999999,
        token_version=1,
        socket=socket,  # type: ignore
    )

    # Publish message - should fall back to deliver_local when Redis is not available
    typing_event = {"type": "typing", "user_id": "user-1", "connection_id": connection_id}
    await manager.publish(connection_id, typing_event)

    assert len(socket.sent) == 1
    assert socket.sent[0]["type"] == "typing"

    await manager.unsubscribe(connection_id, socket)  # type: ignore
