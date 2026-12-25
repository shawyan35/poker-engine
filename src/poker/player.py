from dataclasses import dataclass, field
from poker.card import Card

@dataclass
class Player:
    stack: int
    is_active: bool = True
    bet_this_round: int = 0
    is_all_in: bool = False
    hole_cards: list[Card] = field(default_factory=list)
    contributed_this_hand: int = 0
