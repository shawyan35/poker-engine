import pytest

from poker.api import RoomService


def make_service_with_room():
    service = RoomService()
    created = service.create_room("TEST")
    service.join_room(created["room_id"], "p1", "Alice")
    service.join_room(created["room_id"], "p2", "Bob")
    return service, created["room_id"]


def test_service_creates_and_joins_room():
    service = RoomService()

    created = service.create_room("TEST")
    joined = service.join_room("TEST", "p1", "Alice")

    assert created == {"room_id": "TEST"}
    assert joined == {"room_id": "TEST", "player_id": "p1", "seat": 0}


def test_service_start_and_state_filter_cards_by_viewer():
    service, room_id = make_service_with_room()

    state = service.start_hand(room_id, "p1")

    assert state["state"] == "preflop"
    assert len(state["players"][0]["hole_cards"]) == 2
    assert state["players"][1]["hole_cards"] == []


def test_service_routes_action_and_rejects_wrong_turn():
    service, room_id = make_service_with_room()
    service.start_hand(room_id, "p1")

    state = service.apply_action(room_id, "p1", "call")
    assert state["current_player_id"] == "p2"

    with pytest.raises(ValueError, match="not this player's turn"):
        service.apply_action(room_id, "p1", "check")


def test_service_rejects_unknown_room():
    service = RoomService()

    with pytest.raises(ValueError, match="Room not found"):
        service.get_state("NOPE")
