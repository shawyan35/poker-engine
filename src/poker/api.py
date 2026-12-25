import json
import secrets
import string
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from poker.room import Room


class RoomService:
    """Application service used by HTTP handlers and future WebSockets."""

    def __init__(self) -> None:
        self.rooms: dict[str, Room] = {}

    def create_room(self, room_id: str | None = None) -> dict:
        room_id = room_id or self._new_room_id()
        if room_id in self.rooms:
            raise ValueError("Room already exists")
        self.rooms[room_id] = Room(room_id)
        return {"room_id": room_id}

    def join_room(self, room_id: str, player_id: str, name: str, stack: int = 200) -> dict:
        room = self._get_room(room_id)
        seat = room.add_player(player_id, name, stack)
        return {"room_id": room_id, "player_id": player_id, "seat": seat}

    def start_hand(self, room_id: str, player_id: str) -> dict:
        room = self._get_room(room_id)
        if player_id not in room.players:
            raise ValueError("Player is not in this room")
        room.start_hand()
        return room.public_state(player_id)

    def get_state(self, room_id: str, player_id: str | None = None) -> dict:
        return self._get_room(room_id).public_state(player_id)

    def apply_action(
        self,
        room_id: str,
        player_id: str,
        action: str,
        amount: int | None = None,
    ) -> dict:
        room = self._get_room(room_id)
        return room.apply_action(player_id, action, amount)

    def _get_room(self, room_id: str) -> Room:
        try:
            return self.rooms[room_id]
        except KeyError as error:
            raise ValueError("Room not found") from error

    def _new_room_id(self) -> str:
        alphabet = string.ascii_uppercase + string.digits
        while True:
            room_id = "".join(secrets.choice(alphabet) for _ in range(4))
            if room_id not in self.rooms:
                return room_id


class ApiHandler(BaseHTTPRequestHandler):
    service = RoomService()

    def do_GET(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parsed = urlparse(self.path)
        parts = [part for part in parsed.path.split("/") if part]
        try:
            if len(parts) == 3 and parts[0] == "rooms" and parts[2] == "state":
                player_id = parse_qs(parsed.query).get("player_id", [None])[0]
                result = self.service.get_state(parts[1], player_id)
                self._send_json(200, result)
                return
            self._send_json(404, {"error": "Endpoint not found"})
        except ValueError as error:
            self._send_json(400, {"error": str(error)})

    def do_POST(self) -> None:  # noqa: N802 - required by BaseHTTPRequestHandler
        parts = [part for part in self.path.split("?")[0].split("/") if part]
        try:
            payload = self._read_json()
            if self.path.split("?")[0] == "/rooms":
                self._send_json(201, self.service.create_room(payload.get("room_id")))
                return
            if len(parts) == 3 and parts[0] == "rooms" and parts[2] == "join":
                result = self.service.join_room(
                    parts[1],
                    payload["player_id"],
                    payload["name"],
                    payload.get("stack", 200),
                )
                self._send_json(200, result)
                return
            if len(parts) == 3 and parts[0] == "rooms" and parts[2] == "start":
                result = self.service.start_hand(parts[1], payload["player_id"])
                self._send_json(200, result)
                return
            if len(parts) == 3 and parts[0] == "rooms" and parts[2] == "action":
                result = self.service.apply_action(
                    parts[1],
                    payload["player_id"],
                    payload["action"],
                    payload.get("amount"),
                )
                self._send_json(200, result)
                return
            self._send_json(404, {"error": "Endpoint not found"})
        except (KeyError, TypeError, ValueError, json.JSONDecodeError) as error:
            self._send_json(400, {"error": str(error)})

    def _read_json(self) -> dict:
        length = int(self.headers.get("Content-Length", 0))
        raw_body = self.rfile.read(length)
        payload = json.loads(raw_body or b"{}")
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format: str, *args) -> None:
        return


def run_server(host: str = "127.0.0.1", port: int = 8000) -> None:
    server = ThreadingHTTPServer((host, port), ApiHandler)
    print(f"Poker API listening at http://{host}:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping server.")
    finally:
        server.server_close()


if __name__ == "__main__":
    run_server()
