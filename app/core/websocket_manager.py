from fastapi import WebSocket
from typing import Set

class WebSocketConnectionManager:
    def __init__(self):
        self.active_connections: Set[WebSocket] = set()

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        self.active_connections.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        self.active_connections.remove(websocket)
        await websocket.close()

    async def cleanup(self) -> None:
        for connection in self.active_connections.copy():
            await self.disconnect(connection)