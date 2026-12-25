import pytest

from poker.game import HandState
from poker.room import Room


def make_room():
    room = Room("ABCD")
    room.add_player("p1", "Alice")
    room.add_player("p2", "Bob")
    room.start_hand()
    return room


def test_room_assigns_stable_seats_and_hides_opponent_cards():
    room = make_room()

    alice_view = room.public_state("p1")
    bob_view = room.public_state("p2")

    assert alice_view["your_seat"] == 0
    assert bob_view["your_seat"] == 1
    assert len(alice_view["players"][0]["hole_cards"]) == 2
    assert alice_view["players"][1]["hole_cards"] == []
    assert len(bob_view["players"][1]["hole_cards"]) == 2
    assert bob_view["players"][0]["hole_cards"] == []


def test_room_routes_action_by_player_id():
    room = make_room()

    state = room.apply_action("p1", "call")

    assert room.game.current_player_index == 1
    assert state["current_player_id"] == "p2"
    assert state["players"][0]["stack"] == 190


def test_room_rejects_action_from_player_who_is_not_acting():
    room = make_room()

    with pytest.raises(ValueError, match="not this player's turn"):
        room.apply_action("p2", "check")


def test_completed_room_state_includes_winner_and_reveals_cards():
    room = make_room()
    room.apply_action("p1", "fold")

    state = room.public_state("p2")

    assert room.game.state == HandState.COMPLETE
    assert state["winners"] == ["p2"]
    assert all(len(player["hole_cards"]) == 2 for player in state["players"])


def test_room_rejects_joining_during_a_hand():
    room = make_room()

    with pytest.raises(ValueError, match="during a hand"):
        room.add_player("p3", "Charlie")
