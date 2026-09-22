from enum import Enum
from poker.deck import Deck
from poker.card import Card
from poker.player import Player
from dataclasses import dataclass, field

class HandState(Enum):
    DEALING = "dealing"
    PREFLOP = "preflop"
    FLOP = "flop"
    FLOP_BETTING = "flop_betting"
    TURN = "turn"
    TURN_BETTING = "turn_betting"
    RIVER = "river"
    RIVER_BETTING = "river_betting"
    SHOWDOWN = "showdown"

@dataclass
class Game:
    state: HandState = HandState.DEALING
    pot: int = 0
    current_bet: int = 0
    deck: Deck = field(default_factory=Deck)
    players: list[Player] = field(default_factory=list)
    current_player_index: int = 0

    def add_player(self, stack: int) -> None:
        new_player = Player(stack = stack)
        self.players.append(new_player)
         

