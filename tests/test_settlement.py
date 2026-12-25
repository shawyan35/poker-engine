from poker.card import Card, Rank, Suit
from poker.game import Game, HandState
from poker.player import Player


def card(rank, suit):
    return Card(rank, suit)


def showdown_game(contributions, hands, active=None):
    active = active or [True] * len(contributions)
    players = [
        Player(stack=0, is_active=is_active, contributed_this_hand=contribution)
        for contribution, is_active in zip(contributions, active)
    ]
    game = Game(
        state=HandState.RIVER_BETTING,
        players=players,
        board=[
            card(Rank.TWO, Suit.CLUB),
            card(Rank.THREE, Suit.DIAMOND),
            card(Rank.SEVEN, Suit.HEART),
            card(Rank.NINE, Suit.SPADE),
            card(Rank.JACK, Suit.CLUB),
        ],
        pot=sum(contributions),
    )
    for player, hole_cards in zip(game.players, hands):
        player.hole_cards = hole_cards
    game.showdown()
    return game


def test_showdown_pays_best_hand_and_completes_hand():
    game = showdown_game(
        [10, 10],
        [
            [card(Rank.ACE, Suit.HEART), card(Rank.KING, Suit.DIAMOND)],
            [card(Rank.QUEEN, Suit.HEART), card(Rank.TEN, Suit.DIAMOND)],
        ],
    )

    assert game.state == HandState.COMPLETE
    assert game.winner_indices == [0]
    assert [player.stack for player in game.players] == [20, 0]
    assert game.pot == 0


def test_showdown_splits_tied_pot():
    game = showdown_game(
        [11, 11],
        [
            [card(Rank.ACE, Suit.HEART), card(Rank.KING, Suit.DIAMOND)],
            [card(Rank.ACE, Suit.SPADE), card(Rank.KING, Suit.CLUB)],
        ],
    )

    assert game.winner_indices == [0, 1]
    assert [player.stack for player in game.players] == [11, 11]


def test_showdown_distributes_side_pots_to_eligible_players():
    game = showdown_game(
        [100, 100, 50],
        [
            [card(Rank.KING, Suit.HEART), card(Rank.QUEEN, Suit.HEART)],
            [card(Rank.EIGHT, Suit.HEART), card(Rank.SIX, Suit.HEART)],
            [card(Rank.ACE, Suit.HEART), card(Rank.FOUR, Suit.HEART)],
        ],
    )

    assert game.winner_indices == [2, 0]
    assert [player.stack for player in game.players] == [100, 0, 150]
    assert sum(player.stack for player in game.players) == 250


def test_folded_hand_pays_remaining_player_and_completes():
    game = Game(
        players=[Player(stack=90), Player(stack=90)],
        pot=20,
        state=HandState.FLOP_BETTING,
        current_player_index=0,
    )
    game.players[0].contributed_this_hand = 10
    game.players[1].contributed_this_hand = 10

    game.fold(0)

    assert game.state == HandState.COMPLETE
    assert game.winner_indices == [1]
    assert game.players[1].stack == 110
    assert game.pot == 0
