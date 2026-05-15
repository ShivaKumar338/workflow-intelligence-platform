from collections import defaultdict
from typing import Any
from uuid import UUID

from fastapi import WebSocket


class ConnectionManager:
    def __init__(self) -> None:
        self._project_subscribers: dict[UUID, list[WebSocket]] = defaultdict(list)

    def subscribe_project(self, project_id: UUID, websocket: WebSocket) -> None:
        self._project_subscribers[project_id].append(websocket)

    def disconnect(self, project_id: UUID, websocket: WebSocket) -> None:
        conns = self._project_subscribers.get(project_id)
        if not conns:
            return
        if websocket in conns:
            conns.remove(websocket)

    async def broadcast_project(self, project_id: UUID, message: dict[str, Any]) -> None:
        conns = list(self._project_subscribers.get(project_id, []))
        dead: list[WebSocket] = []
        for ws in conns:
            try:
                await ws.send_json(message)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(project_id, ws)


manager = ConnectionManager()
