from copy import deepcopy

import pytest

from poker.card import Card
from poker.deck import Deck
from poker.game import Game, HandState
from poker.player import Player


def test_start_hand_deals_two_cards_to_each_active_player():
    game = Game()
    game.add_player(200)
    game.add_player(200)
    game.add_player(200)

    game.start_hand()

    assert all(len(player.hole_cards) == 2 for player in game.players)
    assert all(
        all(isinstance(card, Card) for card in player.hole_cards)
        for player in game.players
    )
    assert len({card for player in game.players for card in player.hole_cards}) == 6
    assert len(game.deck) == 46
    assert game.state == HandState.PREFLOP


def test_start_hand_does_not_deal_to_players_without_chips():
    game = Game()
    game.add_player(200)
    game.add_player(200)
    game.add_player(200)
    game.players[2].stack = 0

    game.start_hand()

    assert len(game.players[0].hole_cards) == 2
    assert game.players[0].is_active is True
    assert game.players[2].hole_cards == []
    assert game.players[2].is_active is False
    assert len(game.deck) == 48


def test_start_hand_requires_two_players_with_chips():
    game = Game()
    game.add_player(200)
    game.players[0].stack = 0

    with pytest.raises(ValueError, match="Need at least 2 players with chips"):
        game.start_hand()


@pytest.mark.parametrize(
    "stacks, button, expected_button, sb, bb, first_actor",
    [
        ([200] * 4, 0, 0, 1, 2, 3),
        ([200] * 3, 0, 0, 1, 2, 0),
        ([200] * 4, 3, 3, 0, 1, 2),
        ([200, 0, 200, 200], 0, 0, 2, 3, 0),
        ([0, 200, 200, 200], 0, 1, 2, 3, 1),
        ([200, 200], 0, 0, 0, 1, 0),
        ([200, 200], 1, 1, 1, 0, 1),
        ([200, 0, 200], 0, 0, 0, 2, 0),
    ],
)
def test_blind_positions_and_preflop_order(
    stacks, button, expected_button, sb, bb, first_actor
):
    game = Game(players=[Player(stack=s) for s in stacks], dealer_index=button)

    game.start_hand()

    assert game.dealer_index == expected_button
    assert game.small_blind_index == sb
    assert game.big_blind_index == bb
    assert game.current_player_index == first_actor
    assert game.current_bet == 10
    assert game.pot == 15
    assert game.state == HandState.PREFLOP
    for seat, player in enumerate(game.players):
        expected_blind = 5 if seat == sb else 10 if seat == bb else 0
        assert player.bet_this_round == expected_blind
        assert player.stack == stacks[seat] - expected_blind
    assert sum(p.stack for p in game.players) + game.pot == sum(stacks)


@pytest.mark.parametrize(
    "stacks, contributions, actor",
    [
        ([200, 3, 200], [0, 3, 10], 0),
        ([200, 200, 4], [0, 5, 4], 0),
        ([200, 5, 10], [0, 5, 10], 0),
        ([5, 200], [5, 10], None),
        ([200, 10], [5, 10], 0),
        ([200, 4], [5, 4], None),
        ([3, 4], [3, 4], None),
    ],
)
def test_short_blinds_and_all_in_action_selection(stacks, contributions, actor):
    game = Game(players=[Player(stack=s) for s in stacks])

    game.start_hand()

    if actor is None:
        assert [p.bet_this_round for p in game.players] == [0] * len(stacks)
        assert game.state == HandState.COMPLETE
        assert len(game.board) == 5
        assert game.pot == 0
    else:
        assert [p.bet_this_round for p in game.players] == contributions
    if actor is not None:
        assert [p.stack for p in game.players] == [
            stack - contribution for stack, contribution in zip(stacks, contributions)
        ]
    if actor is not None:
        assert game.pot == sum(contributions)
    if actor is not None:
        assert game.current_bet == 10
        assert game.current_player_index == actor
        assert all(p.is_all_in == (p.stack == 0) for p in game.players)
    else:
        assert game.current_bet == 0
        assert game.current_player_index is None
    assert all(p.is_active and len(p.hole_cards) == 2 for p in game.players)
    assert sum(p.stack for p in game.players) + game.pot == sum(stacks)


def settle_test_hand(game):
    # Stand in for future payout code; no betting/payout API exists yet.
    game.players[0].stack += game.pot
    game.pot = 0
    game.state = HandState.COMPLETE


@pytest.mark.parametrize("player_count", [2, 3, 4])
def test_button_rotates_and_wraps_after_completed_hands(player_count):
    game = Game(players=[Player(stack=200) for _ in range(player_count)])

    for hand_number in range(player_count + 1):
        game.start_hand()
        assert game.dealer_index == hand_number % player_count
        assert len(game.deck) == 52 - 2 * player_count
        assert all(len(p.hole_cards) == 2 for p in game.players)
        assert sum(p.stack for p in game.players) + game.pot == 200 * player_count
        settle_test_hand(game)


def test_rotation_skips_a_busted_player():
    game = Game(players=[Player(stack=200) for _ in range(4)])
    game.start_hand()
    settle_test_hand(game)
    game.players[0].stack += game.players[1].stack
    game.players[1].stack = 0

    game.start_hand()

    assert (game.dealer_index, game.small_blind_index, game.big_blind_index) == (2, 3, 0)
    assert game.current_player_index == 2
    assert not game.players[1].is_active
    assert game.players[1].hole_cards == []


@pytest.mark.parametrize("busted_seat, button, bb", [(0, 2, 1), (1, 2, 0), (2, 1, 0)])
def test_transition_to_heads_up_does_not_repeat_big_blind(busted_seat, button, bb):
    game = Game(players=[Player(stack=200) for _ in range(3)])
    game.start_hand()
    settle_test_hand(game)
    survivor = (busted_seat + 1) % 3
    game.players[survivor].stack += game.players[busted_seat].stack
    game.players[busted_seat].stack = 0

    game.start_hand()

    assert game.dealer_index == game.small_blind_index == button
    assert game.big_blind_index == bb
    assert game.current_player_index == button


def test_restarting_an_active_hand_preserves_chips_and_cards():
    game = Game(players=[Player(stack=200), Player(stack=200)])
    game.start_hand()
    before = deepcopy(game)

    with pytest.raises(ValueError, match="hand is in progress"):
        game.start_hand()

    assert game.players == before.players
    assert game.deck.cards == before.deck.cards
    assert game.board == before.board
    assert game.pot == before.pot
    assert game.current_bet == before.current_bet
    assert game.state == before.state
    assert game.dealer_index == before.dealer_index
    assert game.current_player_index == before.current_player_index


def test_completed_hand_with_unpaid_pot_cannot_restart():
    game = Game(players=[Player(stack=200), Player(stack=200)])
    game.start_hand()
    game.state = HandState.COMPLETE

    with pytest.raises(ValueError, match="pot must be settled"):
        game.start_hand()

    assert game.pot == 15
    assert [p.stack for p in game.players] == [195, 190]


@pytest.mark.parametrize("sb, bb", [(0, 10), (-5, 10), (10, 5)])
def test_invalid_blinds_are_rejected_before_chips_move(sb, bb):
    game = Game(players=[Player(stack=200), Player(stack=200)], small_blind=sb, big_blind=bb)
    with pytest.raises(ValueError, match="Blinds must satisfy"):
        game.start_hand()
    assert [p.stack for p in game.players] == [200, 200]
    assert game.pot == 0


def test_configured_blinds():
    game = Game(players=[Player(stack=200), Player(stack=200)], small_blind=10, big_blind=20)
    game.start_hand()
    assert [p.bet_this_round for p in game.players] == [10, 20]
    assert game.current_bet == 20
    assert game.pot == 30


@pytest.mark.parametrize("dealer_index", [-1, 2])
def test_invalid_button_is_rejected_before_chips_move(dealer_index):
    game = Game(players=[Player(stack=200), Player(stack=200)], dealer_index=dealer_index)

    with pytest.raises(ValueError, match="Dealer index"):
        game.start_hand()

    assert [p.stack for p in game.players] == [200, 200]
    assert game.pot == 0


def test_dealing_starts_left_of_button_and_skips_empty_seats(monkeypatch):
    monkeypatch.setattr(Deck, "shuffle", lambda self: None)
    expected_cards = Deck().deal(6)
    game = Game(players=[Player(stack=s) for s in [200, 0, 200, 200]])

    game.start_hand()

    for position, seat in enumerate([2, 3, 0]):
        assert game.players[seat].hole_cards == [expected_cards[position], expected_cards[position + 3]]
