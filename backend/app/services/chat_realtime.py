"""Fan-out manager and multi-worker broker for authenticated chat connections.

Provides an in-process memory broker for single-instance / development setups,
and a pluggable distributed Redis pub/sub broker for multi-worker production deployments.
"""

from __future__ import annotations

import asyncio
import json
import logging
import os
from typing import Any, Protocol

from fastapi import WebSocket
from starlette.concurrency import run_in_threadpool

from app.services.chat_service import ChatService
from app.services.errors import ResourceNotFoundError

logger = logging.getLogger(__name__)


class ChatBroker(Protocol):
    """Protocol for chat message broadcasting across workers."""

    async def publish(self, connection_id: str, message: dict[str, Any]) -> None:
        ...

    async def start(self) -> None:
        ...

    async def stop(self) -> None:
        ...


class InMemoryChatBroker:
    """Local in-process broadcast broker."""

    def __init__(self, manager: ChatRealtimeManager) -> None:
        self._manager = manager

    async def publish(self, connection_id: str, message: dict[str, Any]) -> None:
        await self._manager.deliver_local(connection_id, message)

    async def start(self) -> None:
        pass

    async def stop(self) -> None:
        pass


class RedisChatBroker:
    """Distributed Redis Pub/Sub broker for horizontal multi-worker deployments."""

    def __init__(self, manager: ChatRealtimeManager, redis_url: str) -> None:
        self._manager = manager
        self._redis_url = redis_url
        self._redis_client: Any = None
        self._pubsub_task: asyncio.Task[None] | None = None
        self._running = False

    async def start(self) -> None:
        try:
            import redis.asyncio as aioredis  # type: ignore[import-not-found]

            self._redis_client = aioredis.from_url(
                self._redis_url,
                decode_responses=True,
            )
            self._running = True
            self._pubsub_task = asyncio.create_task(self._listen_loop())
            logger.info("Connected distributed Redis chat broker to %s", self._redis_url)
        except Exception as exc:
            logger.warning(
                "Could not initialize Redis chat broker (%s); using in-process fallback.",
                exc,
            )
            self._redis_client = None

    async def stop(self) -> None:
        self._running = False
        if self._pubsub_task and not self._pubsub_task.done():
            self._pubsub_task.cancel()
            try:
                await self._pubsub_task
            except asyncio.CancelledError:
                pass
        if self._redis_client:
            await self._redis_client.close()
            self._redis_client = None

    async def publish(self, connection_id: str, message: dict[str, Any]) -> None:
        if self._redis_client is not None:
            try:
                channel = f"medconnect:chat:{connection_id}"
                payload = json.dumps({"connection_id": connection_id, "message": message})
                await self._redis_client.publish(channel, payload)
                return
            except Exception as exc:
                logger.warning("Failed to publish to Redis (%s); delivering locally.", exc)
        await self._manager.deliver_local(connection_id, message)

    async def _listen_loop(self) -> None:
        if self._redis_client is None:
            return
        try:
            pubsub = self._redis_client.pubsub()
            await pubsub.psubscribe("medconnect:chat:*")
            while self._running:
                raw = await pubsub.get_message(
                    ignore_subscribe_messages=True,
                    timeout=1.0,
                )
                if raw and raw.get("type") in ("pmessage", "message"):
                    try:
                        data = json.loads(raw.get("data", "{}"))
                        conn_id = data.get("connection_id")
                        msg = data.get("message")
                        if conn_id and msg:
                            await self._manager.deliver_local(conn_id, msg)
                    except Exception:
                        pass
                await asyncio.sleep(0.01)
        except asyncio.CancelledError:
            pass
        except Exception as exc:
            logger.error("Redis pubsub listener encountered error: %s", exc)


class ChatRealtimeManager:
    """Tracks active local WebSockets and coordinates broadcast via broker."""

    def __init__(self) -> None:
        self._subscribers: dict[str, dict[WebSocket, tuple[str, str, int, int]]] = {}
        self._lock = asyncio.Lock()
        redis_url = os.environ.get("REDIS_URL") or os.environ.get("CHAT_BROKER_URL")
        if redis_url:
            self._broker: ChatBroker = RedisChatBroker(self, redis_url)
        else:
            self._broker = InMemoryChatBroker(self)

    def set_broker(self, broker: ChatBroker) -> None:
        """Allows testing or configuring custom broker implementations."""
        self._broker = broker

    async def start(self) -> None:
        await self._broker.start()

    async def stop(self) -> None:
        await self._broker.stop()

    async def subscribe(
        self,
        connection_id: str,
        user_id: str,
        token_id: str,
        token_expires_at: int,
        token_version: int,
        socket: WebSocket,
    ) -> None:
        async with self._lock:
            self._subscribers.setdefault(connection_id, {})[socket] = (
                user_id,
                token_id,
                token_expires_at,
                token_version,
            )

    async def unsubscribe(self, connection_id: str, socket: WebSocket) -> None:
        async with self._lock:
            subscribers = self._subscribers.get(connection_id)
            if subscribers is None:
                return
            subscribers.pop(socket, None)
            if not subscribers:
                self._subscribers.pop(connection_id, None)

    async def publish(self, connection_id: str, message: dict[str, Any]) -> None:
        """Broadcasts a message across the configured broker."""
        await self._broker.publish(connection_id, message)

    async def deliver_local(self, connection_id: str, message: dict[str, Any]) -> None:
        """Delivers a broadcast message to all local WebSockets for this connection."""
        async with self._lock:
            subscribers = tuple(self._subscribers.get(connection_id, {}).items())
        stale: list[WebSocket] = []
        for socket, auth in subscribers:
            try:
                await run_in_threadpool(
                    ChatService.require_active_participant,
                    auth[0],
                    connection_id,
                    *auth[1:],
                )
                await socket.send_json(message)
            except ResourceNotFoundError:
                await socket.close(code=4403)
                stale.append(socket)
            except Exception:
                stale.append(socket)
        for socket in stale:
            await self.unsubscribe(connection_id, socket)


chat_realtime = ChatRealtimeManager()
