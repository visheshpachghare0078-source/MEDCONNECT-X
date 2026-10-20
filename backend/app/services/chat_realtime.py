"""In-process fan-out for authenticated chat connections.

This is a single-process pilot transport. Deployments with multiple API workers
must replace the manager with a shared broker before enabling realtime chat.
"""

from __future__ import annotations

import asyncio

from fastapi import WebSocket
from starlette.concurrency import run_in_threadpool

from app.services.chat_service import ChatService
from app.services.errors import ResourceNotFoundError


class ChatRealtimeManager:
    def __init__(self) -> None:
        self._subscribers: dict[str, dict[WebSocket, tuple[str, str, int, int]]] = {}
        self._lock = asyncio.Lock()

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

    async def publish(self, connection_id: str, message: dict[str, object]) -> None:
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
