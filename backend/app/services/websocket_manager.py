import json
from collections import defaultdict
from fastapi import WebSocket


class WebSocketManager:
    def __init__(self):
        self._connections: dict[str, list[WebSocket]] = defaultdict(list)

    async def connect(self, user_id: str, websocket: WebSocket):
        await websocket.accept()
        self._connections[user_id].append(websocket)

    def disconnect(self, user_id: str, websocket: WebSocket):
        self._connections[user_id].remove(websocket)
        if not self._connections[user_id]:
            del self._connections[user_id]

    async def send(self, user_id: str, message: dict):
        dead = []
        for ws in self._connections.get(user_id, []):
            try:
                await ws.send_text(json.dumps(message))
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._connections[user_id].remove(ws)

    async def broadcast_all(self, message: dict):
        for user_id in list(self._connections.keys()):
            await self.send(user_id, message)


ws_manager = WebSocketManager()
