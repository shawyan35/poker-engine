import asyncio
import json

from poker.realtime import WebSocketHub


class FakeWebSocket:
    def __init__(self):
        self.messages = []

    async def send(self, raw_message):
        self.messages.append(json.loads(raw_message))


def test_websocket_hub_broadcasts_private_state_after_actions():
    async def scenario():
        hub = WebSocketHub()
        alice = FakeWebSocket()
        bob = FakeWebSocket()

        await hub.handle_message(alice, {"type": "create_room", "room_id": "TEST"})
        await hub.handle_message(
            alice,
            {
                "type": "join",
                "room_id": "TEST",
                "player_id": "p1",
                "name": "Alice",
            },
        )
        await hub.handle_message(
            bob,
            {
                "type": "join",
                "room_id": "TEST",
                "player_id": "p2",
                "name": "Bob",
            },
        )
        await hub.handle_message(alice, {"type": "start"})

        alice_state = alice.messages[-1]["data"]
        bob_state = bob.messages[-1]["data"]
        assert len(alice_state["players"][0]["hole_cards"]) == 2
        assert alice_state["players"][1]["hole_cards"] == []
        assert len(bob_state["players"][1]["hole_cards"]) == 2
        assert bob_state["players"][0]["hole_cards"] == []

        await hub.handle_message(alice, {"type": "action", "action": "call"})

        assert alice.messages[-1]["type"] == "state"
        assert alice.messages[-1]["data"]["current_player_id"] == "p2"
        assert bob.messages[-1]["data"]["current_player_id"] == "p2"

    asyncio.run(scenario())


def test_websocket_hub_rejects_action_before_joining():
    async def scenario():
        hub = WebSocketHub()
        websocket = FakeWebSocket()

        await hub.handle_message(websocket, {"type": "action", "action": "call"})

        assert websocket.messages[-1] == {
            "type": "error",
            "message": "Join a room before sending this message",
        }

    asyncio.run(scenario())


def test_websocket_hub_rejects_second_player_on_same_connection():
    async def scenario():
        hub = WebSocketHub()
        websocket = FakeWebSocket()

        await hub.handle_message(websocket, {"type": "create_room", "room_id": "TEST"})
        await hub.handle_message(
            websocket,
            {
                "type": "join",
                "room_id": "TEST",
                "player_id": "p1",
                "name": "Alice",
            },
        )
        await hub.handle_message(
            websocket,
            {
                "type": "join",
                "room_id": "TEST",
                "player_id": "p2",
                "name": "Bob",
            },
        )

        assert websocket.messages[-1] == {
            "type": "error",
            "message": "This tab is already connected as a player; use another tab",
        }
        assert hub.connections[websocket].player_id == "p1"

    asyncio.run(scenario())
