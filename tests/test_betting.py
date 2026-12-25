from copy import deepcopy

import pytest

from poker.deck import Deck
from poker.game import Game, HandState
from poker.player import Player


def started_game(stacks=(200, 200, 200), dealer_index=0):
    game = Game(players=[Player(stack=s) for s in stacks], dealer_index=dealer_index)
    game.start_hand()
    return game


def snapshot(game):
    # Compare the deck's contents rather than its object identity.
    return deepcopy({**vars(game), "deck": game.deck.cards})


def test_matching_blinds_does_not_skip_big_blinds_turn():
    game = started_game()

    game.call(0)
    assert game.players[0].stack == 190
    assert game.players[0].bet_this_round == 10
    assert game.pot == 25
    assert game.current_player_index == 1

    game.call(1)
    assert [p.bet_this_round for p in game.players] == [10, 10, 10]
    assert [p.stack for p in game.players] == [190, 190, 190]
    assert game.current_player_index == 2
    assert game.state == HandState.PREFLOP
    assert game.board == []

    game.check(2)
    assert game.state == HandState.FLOP_BETTING
    assert game.current_player_index == 1
    assert len(game.board) == 3
    assert game.current_bet == 0
    assert [p.bet_this_round for p in game.players] == [0, 0, 0]
    assert game.pot == 30
    assert sum(p.stack for p in game.players) + game.pot == 600


def test_flop_burns_one_card_and_preserves_hole_cards(monkeypatch):
    monkeypatch.setattr(Deck, "shuffle", lambda self: None)
    expected_deck = Deck()
    expected_deck.deal(6)
    burn = expected_deck.deal(1)[0]
    expected_flop = expected_deck.deal(3)
    game = started_game()
    hole_cards = [p.hole_cards[:] for p in game.players]

    game.call(0)
    game.call(1)
    game.check(2)

    assert game.board == expected_flop
    assert game.deck.cards == expected_deck.cards
    assert len(game.deck) == 42
    assert burn not in game.board and burn not in game.deck.cards
    assert [p.hole_cards for p in game.players] == hole_cards
    all_remaining_cards = game.board + game.deck.cards + sum(hole_cards, [])
    assert len(set(all_remaining_cards)) == 51


@pytest.mark.parametrize(
    "stacks, button, preflop_seats, flop_first",
    [
        ([200, 200], 0, [0, 1], 1),
        ([200, 200], 1, [1, 0], 0),
        ([200, 0, 200, 200], 0, [0, 2, 3], 2),
        ([200] * 4, 3, [2, 3, 0, 1], 0),
    ],
)
def test_flop_order_begins_left_of_button(stacks, button, preflop_seats, flop_first):
    game = started_game(stacks, button)
    for seat in preflop_seats[:-1]:
        assert game.current_player_index == seat
        game.call(seat)
    game.check(preflop_seats[-1])

    assert game.current_player_index == flop_first
    assert game.state == HandState.FLOP_BETTING


@pytest.mark.parametrize(
    "stacks, actions, pot, first_actor",
    [
        ([200, 3, 200], [("call", 0), ("check", 2)], 23, 2),
        ([200, 200, 4], [("call", 0), ("call", 1)], 24, 1),
        ([7, 200, 200], [("call", 0), ("call", 1), ("check", 2)], 27, 1),
        ([200, 8], [("call", 0)], 16, None),
        ([8, 200], [("call", 0)], 18, None),
        ([200, 5, 10], [("call", 0)], 25, None),
    ],
)
def test_all_in_players_do_not_block_the_flop(stacks, actions, pot, first_actor):
    game = started_game(stacks)
    for action, seat in actions:
        getattr(game, action)(seat)

    if first_actor is None:
        assert game.state == HandState.COMPLETE
        assert len(game.board) == 5
        assert game.pot == 0
        assert game.current_player_index is None
    else:
        assert game.state == HandState.FLOP_BETTING
        assert game.pot == pot
        assert game.current_player_index == first_actor
    assert all(p.stack >= 0 for p in game.players)
    assert all(p.is_active for p in game.players)
    if game.state != HandState.COMPLETE:
        assert all(p.is_all_in == (p.stack == 0) for p in game.players)
    assert sum(p.stack for p in game.players) + game.pot == sum(stacks)


@pytest.mark.parametrize("stacks", [(5, 200), (3, 4), (200, 4)])
def test_flop_can_be_opened_when_blinds_leave_no_decisions(stacks):
    game = started_game(stacks)
    assert len(game.board) == 5
    assert game.state == HandState.COMPLETE
    assert game.current_player_index is None
    assert game.pot == 0


@pytest.mark.parametrize("action, seat", [("check", 0), ("call", 1), ("call", -1), ("call", 3), ("call", None), ("call", True)])
def test_invalid_actions_leave_the_game_unchanged(action, seat):
    game = started_game()
    before = snapshot(game)

    with pytest.raises(ValueError):
        getattr(game, action)(seat)

    assert snapshot(game) == before


def test_cannot_call_when_big_blind_owes_nothing():
    game = started_game()
    game.call(0)
    game.call(1)
    before = snapshot(game)

    with pytest.raises(ValueError, match="Nothing to call"):
        game.call(2)

    assert snapshot(game) == before


def test_cannot_deal_flop_before_big_blind_checks():
    game = started_game()
    game.call(0)
    game.call(1)
    before = snapshot(game)

    with pytest.raises(ValueError, match="not complete"):
        game.deal_flop()

    assert snapshot(game) == before


def test_cannot_deal_flop_twice():
    game = started_game()
    game.call(0)
    game.call(1)
    game.check(2)
    before = snapshot(game)

    with pytest.raises(ValueError, match="only be dealt after preflop"):
        game.deal_flop()

    assert snapshot(game) == before


def test_checking_around_flop_requires_every_players_action():
    game = started_game()
    game.call(0)
    game.call(1)
    game.check(2)
    board = game.board[:]
    for seat, next_seat in [(1, 2), (2, 0), (0, 1)]:
        game.check(seat)
        assert game.current_player_index == next_seat
        if seat != 0:
            assert game.board == board
        assert game.pot == 30
    assert len(game.board) == 4
    assert game.state == HandState.TURN_BETTING


def test_fold_removes_player_and_passes_action():
    game = started_game()

    game.fold(0)

    assert game.players[0].is_active is False
    assert game.current_player_index == 1
    assert game.pot == 15
    assert sum(player.stack for player in game.players) + game.pot == 600


def test_fold_ending_hand_moves_to_showdown():
    game = started_game(stacks=(200, 200))

    game.fold(0)

    assert game.state == HandState.COMPLETE
    assert game.current_player_index is None
    assert game.players[0].is_active is False
    assert game.players[1].is_active is True
    assert game.pot == 0
    assert game.winner_indices == [1]


def finish_preflop(game):
    game.call(game.current_player_index)
    game.call(game.current_player_index)
    game.check(game.current_player_index)


def test_bet_starts_flop_action_and_reopens_other_players():
    game = started_game()
    finish_preflop(game)

    assert game.state == HandState.FLOP_BETTING
    assert game.current_player_index == 1

    game.bet(1, 20)

    assert game.current_bet == 20
    assert game.players[1].bet_this_round == 20
    assert game.pot == 50
    assert game.current_player_index == 2

    game.call(2)
    game.call(0)
    assert game.current_player_index == 1
    assert game.state == HandState.TURN_BETTING
    assert len(game.board) == 4
    assert game.pot == 90


def test_raise_requires_minimum_raise_size_and_reopens_action():
    game = started_game()

    game.raise_bet(0, 20)
    assert game.current_bet == 20
    assert game.current_player_index == 1

    with pytest.raises(ValueError, match="Minimum raise is 30"):
        game.raise_bet(1, 25)

    game.call(1)
    game.call(2)
    assert game.state == HandState.FLOP_BETTING
    assert game.board


@pytest.mark.parametrize(
    "action, amount, message",
    [
        ("bet", 5, "Minimum bet"),
        ("raise_bet", 10, "raise must exceed"),
        ("raise_bet", 15, "Minimum raise"),
    ],
)
def test_invalid_wagers_leave_the_game_unchanged(action, amount, message):
    game = started_game()
    if action == "bet":
        finish_preflop(game)
    before = snapshot(game)

    with pytest.raises(ValueError, match=message):
        getattr(game, action)(game.current_player_index, amount)

    assert snapshot(game) == before


def test_bet_is_rejected_when_a_bet_already_exists():
    game = started_game()
    game.raise_bet(0, 20)
    before = snapshot(game)

    with pytest.raises(ValueError, match="A bet already exists"):
        game.bet(game.current_player_index, 20)

    assert snapshot(game) == before


@pytest.mark.parametrize("state", [HandState.DEALING, HandState.COMPLETE, HandState.SHOWDOWN])
@pytest.mark.parametrize("action", ["check", "call"])
def test_actions_outside_supported_betting_rounds_are_rejected(state, action):
    game = Game(state=state, players=[Player(stack=200), Player(stack=200)])
    before = snapshot(game)
    with pytest.raises(ValueError, match="No supported betting round"):
        getattr(game, action)(0)
    assert snapshot(game) == before
