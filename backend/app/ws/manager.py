"""Authenticated WebSocket fan-out with per-connection bounded queues."""
from __future__ import annotations

import asyncio
import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

from fastapi import WebSocket, WebSocketDisconnect
from jose import JWTError, jwt

from app.core.config import get_settings
from app.core.permissions import Role, has_permission
from app.core.security import verify_token
from app.models.user import User


class EventEnvelope:
    @staticmethod
    def build(
        event_type: str,
        payload: dict[str, Any],
        org_id: uuid.UUID | str,
        source: str = "backend",
    ) -> dict[str, Any]:
        return {
            "event_id": f"evt_{uuid.uuid4().hex[:16]}",
            "event_type": event_type,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": source,
            "organization_id": str(org_id),
            "payload": payload,
        }


# eq=False preserves identity-based hashing so Connection objects can be
# registered in the manager's set and removed by the same instance.
@dataclass(eq=False)
class Connection:
    websocket: WebSocket
    user_id: uuid.UUID
    org_id: uuid.UUID
    role: Role
    queue: asyncio.Queue[str] = field(default_factory=lambda: asyncio.Queue(maxsize=100))
    worker_id: uuid.UUID | None = None


class ConnectionManager:
    def __init__(self) -> None:
        self._connections: set[Connection] = set()
        self._lock = asyncio.Lock()

    async def connect(self, websocket: WebSocket, token: str) -> Connection:
        """Authenticate by query token, then accept and register the socket."""
        try:
            payload = verify_token(token, expected_type="access")
            role = Role(str(payload["role"]))
            conn = Connection(
                websocket=websocket,
                user_id=uuid.UUID(str(payload["sub"])),
                org_id=uuid.UUID(str(payload["org_id"])),
                role=role,
                worker_id=uuid.UUID(payload["worker_id"]) if payload.get("worker_id") else None,
            )
        except (ValueError, KeyError, JWTError) as exc:
            await websocket.close(code=4401)
            raise ValueError("Invalid WebSocket credentials") from exc

        await websocket.accept()
        async with self._lock:
            self._connections.add(conn)
        return conn

    async def disconnect(self, conn: Connection) -> None:
        async with self._lock:
            self._connections.discard(conn)

    async def broadcast(
        self,
        event: dict[str, Any],
        *,
        org_id: uuid.UUID | str,
        worker_id: uuid.UUID | str | None = None,
        required_permission: str | None = None,
    ) -> int:
        """Queue an event for authorized connections. Slow consumers are skipped."""
        message = json.dumps(event, default=str)
        org = str(org_id)
        wid = str(worker_id) if worker_id else None
        sent = 0
        async with self._lock:
            targets = list(self._connections)
        for conn in targets:
            if str(conn.org_id) != org:
                continue
            if required_permission and not has_permission(conn.role, required_permission):
                continue
            if wid and conn.role == Role.WORKER and str(conn.worker_id) != wid:
                continue
            try:
                conn.queue.put_nowait(message)
                sent += 1
            except asyncio.QueueFull:
                pass  # bounded queue / backpressure: drop live event, DB remains source of truth
        return sent

    async def pump(self, conn: Connection) -> None:
        """Send queued events and a heartbeat ping every 20s."""
        try:
            while True:
                try:
                    message = await asyncio.wait_for(conn.queue.get(), timeout=20.0)
                    await conn.websocket.send_text(message)
                except TimeoutError:
                    await conn.websocket.send_text(json.dumps({"event_type": "heartbeat"}))
        except (WebSocketDisconnect, RuntimeError, OSError):
            return
        finally:
            await self.disconnect(conn)

    @property
    def connection_count(self) -> int:
        return len(self._connections)


manager = ConnectionManager()
