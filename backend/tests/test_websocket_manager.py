"""Regression tests for authenticated WebSocket registration and fan-out."""
from __future__ import annotations

import asyncio
import json
import uuid

from app.core.permissions import Permission, Role
from app.core.security import create_access_token
from app.ws.manager import EventEnvelope, ConnectionManager


class FakeWebSocket:
    """Minimal ASGI socket stand-in for the connection manager."""

    def __init__(self) -> None:
        self.accepted = False
        self.closed = False
        self.sent: list[str] = []

    async def accept(self) -> None:
        self.accepted = True

    async def close(self, code: int = 1000) -> None:
        self.closed = True

    async def send_text(self, message: str) -> None:
        self.sent.append(message)


async def test_connection_registers_and_receives_authorized_broadcast() -> None:
    manager = ConnectionManager()
    websocket = FakeWebSocket()
    org_id = uuid.uuid4()
    token = create_access_token(str(uuid.uuid4()), Role.SUPERVISOR.value, str(org_id))

    conn = await manager.connect(websocket, token)

    assert websocket.accepted is True
    assert manager.connection_count == 1

    sent = await manager.broadcast(
        EventEnvelope.build("simulation.event", {"value": 1}, org_id),
        org_id=org_id,
        required_permission=Permission.VIEW_ALERTS.value,
    )

    assert sent == 1
    message = json.loads(await asyncio.wait_for(conn.queue.get(), timeout=1.0))
    assert message["event_type"] == "simulation.event"
    assert message["payload"] == {"value": 1}

    await manager.disconnect(conn)
    assert manager.connection_count == 0


async def test_broadcast_excludes_other_organizations() -> None:
    manager = ConnectionManager()
    org_id = uuid.uuid4()
    token = create_access_token(str(uuid.uuid4()), Role.SUPERVISOR.value, str(org_id))
    conn = await manager.connect(FakeWebSocket(), token)

    sent = await manager.broadcast(
        EventEnvelope.build("simulation.event", {}, uuid.uuid4()),
        org_id=uuid.uuid4(),
    )

    assert sent == 0
    assert conn.queue.empty()
    await manager.disconnect(conn)
