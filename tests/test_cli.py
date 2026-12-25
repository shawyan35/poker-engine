from poker.card import Card, Rank, Suit
from poker.cli import _apply_action, _format_cards
from poker.game import Game, HandState
from poker.player import Player


def test_format_cards_uses_poker_symbols():
    cards = [Card(Rank.ACE, Suit.SPADE), Card(Rank.TEN, Suit.HEART)]

    assert _format_cards(cards) == "As Th"
    assert _format_cards([]) == "-"


def test_apply_action_routes_terminal_commands():
    game = Game(players=[Player(stack=200), Player(stack=200)])
    game.start_hand()

    _apply_action(game, 0, "call")

    assert game.current_player_index == 1
    assert game.players[0].bet_this_round == 10
    assert game.state == HandState.PREFLOP
