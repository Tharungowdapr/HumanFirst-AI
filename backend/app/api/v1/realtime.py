"""WebSocket endpoint for authenticated, organization-scoped live updates."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query

from app.ws.manager import manager

router = APIRouter(tags=["realtime"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="Short-lived access JWT"),
) -> None:
    try:
        conn = await manager.connect(websocket, token)
    except ValueError:
        return
    await manager.pump(conn)
