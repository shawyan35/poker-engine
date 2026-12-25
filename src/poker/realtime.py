import asyncio
import json
from dataclasses import dataclass
from typing import Any

import websockets

from poker.api import RoomService


@dataclass
class Connection:
    websocket: Any
    room_id: str
    player_id: str


class WebSocketHub:
    """Routes WebSocket messages and broadcasts room-specific state."""

    def __init__(self, service: RoomService | None = None) -> None:
        self.service = service or RoomService()
        self.connections: dict[Any, Connection] = {}

    async def handle_message(self, websocket: Any, message: dict) -> None:
        try:
            message_type = message.get("type")
            if message_type == "create_room":
                result = self.service.create_room(message.get("room_id"))
                await self._send(websocket, {"type": "room_created", "data": result})
                return

            if message_type == "join":
                if websocket in self.connections:
                    raise ValueError(
                        "This tab is already connected as a player; use another tab"
                    )
                room_id = message["room_id"]
                player_id = message["player_id"]
                self.service.join_room(
                    room_id,
                    player_id,
                    message["name"],
                    message.get("stack", 200),
                )
                self.connections[websocket] = Connection(websocket, room_id, player_id)
                await self.broadcast(room_id)
                return

            connection = self._get_connection(websocket)
            if message_type == "start":
                self.service.start_hand(connection.room_id, connection.player_id)
                await self.broadcast(connection.room_id)
                return

            if message_type == "action":
                self.service.apply_action(
                    connection.room_id,
                    connection.player_id,
                    message["action"],
                    message.get("amount"),
                )
                await self.broadcast(connection.room_id)
                return

            raise ValueError("Unknown message type")
        except (KeyError, TypeError, ValueError) as error:
            await self._send(websocket, {"type": "error", "message": str(error)})

    async def broadcast(self, room_id: str) -> None:
        room_connections = [
            connection
            for connection in self.connections.values()
            if connection.room_id == room_id
        ]
        for connection in room_connections:
            state = self.service.get_state(room_id, connection.player_id)
            await self._send(connection.websocket, {"type": "state", "data": state})

    def disconnect(self, websocket: Any) -> None:
        self.connections.pop(websocket, None)

    def _get_connection(self, websocket: Any) -> Connection:
        try:
            return self.connections[websocket]
        except KeyError as error:
            raise ValueError("Join a room before sending this message") from error

    @staticmethod
    async def _send(websocket: Any, message: dict) -> None:
        await websocket.send(json.dumps(message))


async def _handle_websocket(websocket: Any, _path: str, hub: WebSocketHub) -> None:
    try:
        async for raw_message in websocket:
            try:
                message = json.loads(raw_message)
                if not isinstance(message, dict):
                    raise ValueError("Message must be a JSON object")
                await hub.handle_message(websocket, message)
            except (json.JSONDecodeError, ValueError) as error:
                await hub._send(websocket, {"type": "error", "message": str(error)})
    finally:
        hub.disconnect(websocket)


def run_realtime_server(host: str = "127.0.0.1", port: int = 8765) -> None:
    hub = WebSocketHub()

    async def handler(websocket: Any, path: str) -> None:
        await _handle_websocket(websocket, path, hub)

    async def serve() -> None:
        async with websockets.serve(handler, host, port):
            print(f"Poker WebSocket server listening at ws://{host}:{port}")
            await asyncio.Future()

    try:
        asyncio.run(serve())
    except KeyboardInterrupt:
        print("\nStopping WebSocket server.")


if __name__ == "__main__":
    run_realtime_server()
