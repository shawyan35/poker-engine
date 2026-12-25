from enum import Enum
from poker.deck import Deck
from poker.card import Card
from poker.player import Player
from poker.evaluator import evaluate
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
    COMPLETE = "complete"

@dataclass
class Game:
    state: HandState = HandState.DEALING
    pot: int = 0
    current_bet: int = 0
    deck: Deck = field(default_factory=Deck)
    players: list[Player] = field(default_factory=list)
    board: list[Card] = field(default_factory=list)

    current_player_index: int | None = None
    dealer_index: int = 0
    small_blind_index: int | None = field(default=None, init=False)
    big_blind_index: int | None = field(default=None, init=False)
    _pending_players: set[int] = field(default_factory=set, init=False, repr=False)
    winner_indices: list[int] = field(default_factory=list, init=False)

    small_blind: int = 5
    big_blind: int = 10
    _last_raise_size: int = field(default=10, init=False, repr=False)

    def add_player(self, stack: int) -> None:
        minimum_buy_in = 20 * self.big_blind
        if stack < minimum_buy_in:
            raise ValueError(f"Minimum buy-in is {minimum_buy_in} chips")
        new_player = Player(stack = stack)
        self.players.append(new_player)

    def start_hand(self) -> None:
        if self.state not in (HandState.DEALING, HandState.COMPLETE):
            raise ValueError("Cannot start a new hand while a hand is in progress")
        if self.pot != 0:
            raise ValueError("The previous pot must be settled before starting a hand")

        eligible_players = [player for player in self.players if player.stack > 0]

        if len(eligible_players) < 2:
            raise ValueError("Need at least 2 players with chips to begin")
        if not 0 <= self.dealer_index < len(self.players):
            raise ValueError("Dealer index must refer to an existing seat")
        if not 0 < self.small_blind <= self.big_blind:
            raise ValueError("Blinds must satisfy 0 < small blind <= big blind")
        is_first_hand = self.state == HandState.DEALING
        previous_big_blind = self.big_blind_index
        self.deck = Deck()
        self.deck.shuffle()
        self.board.clear()
        self.pot = 0
        self.current_bet = 0
        self._last_raise_size = self.big_blind
        self.winner_indices.clear()

        for player in self.players:
            player.hole_cards.clear()
            player.bet_this_round = 0
            player.contributed_this_hand = 0
            player.is_all_in = False
            player.is_active = player.stack > 0

        if not is_first_hand or not self.players[self.dealer_index].is_active:
            self.dealer_index = self._next_active_seat(self.dealer_index)

        if len(eligible_players) == 2:
            # On entering heads-up, avoid giving the surviving BB two BBs in a row.
            if not is_first_hand and previous_big_blind is not None:
                self.big_blind_index = self._next_active_seat(previous_big_blind)
                self.dealer_index = self._next_active_seat(self.big_blind_index)
            else:
                self.big_blind_index = self._next_active_seat(self.dealer_index)
            self.small_blind_index = self.dealer_index
        else:
            self.small_blind_index = self._next_active_seat(self.dealer_index)
            self.big_blind_index = self._next_active_seat(self.small_blind_index)

        # Deal clockwise, beginning with the first active seat after the button.
        for _ in range(2):
            seat = self.dealer_index
            for _ in eligible_players:
                seat = self._next_active_seat(seat)
                self.players[seat].hole_cards.extend(self.deck.deal(1))

        self._post_blind(self.small_blind_index, self.small_blind)
        self._post_blind(self.big_blind_index, self.big_blind)
        # A short all-in big blind does not lower the normal opening bet.
        self.current_bet = self.big_blind

        self.state = HandState.PREFLOP
        self._begin_betting_round(self.big_blind_index)

    def check(self, seat: int) -> None:
        """Pass the action without paying chips, only when nothing is owed."""
        self._validate_turn(seat)
        if self._amount_to_call(seat) > 0:
            raise ValueError("Cannot check while facing a bet")
        self._finish_action(seat)

    def fold(self, seat: int) -> None:
        """Fold the acting player out of the current hand."""
        self._validate_turn(seat)
        self.players[seat].is_active = False
        self._pending_players.discard(seat)

        active_players = [player for player in self.players if player.is_active]
        if len(active_players) <= 1:
            self._pending_players.clear()
            self.current_player_index = None
            self._settle_folded_hand()
            return

        self._select_next_actor(seat)

    def bet(self, seat: int, amount: int) -> None:
        """Place the first bet of a street.

        ``amount`` is the total amount this player will have contributed on
        this street, not just the number of chips added now.
        """
        self._validate_turn(seat)
        self._validate_wager_amount(amount)
        if self.current_bet != 0:
            raise ValueError("A bet already exists; use raise instead")
        if amount < self.big_blind:
            raise ValueError(f"Minimum bet is {self.big_blind}")
        if self._actable_player_count() < 2:
            raise ValueError("No opponent can contest this bet")
        self._wager(seat, amount)
        self.current_bet = amount
        self._last_raise_size = amount
        self._reopen_action_after_wager(seat)

    def raise_bet(self, seat: int, amount: int) -> None:
        """Raise to a new total street contribution.

        A full raise must be at least the size of the previous full raise. A
        player may move all-in for less than that minimum, but that short
        raise does not increase the minimum or reopen action for players who
        already acted.
        """
        self._validate_turn(seat)
        self._validate_wager_amount(amount)
        if self.current_bet == 0:
            raise ValueError("There is no bet to raise")
        if self._actable_player_count() < 2:
            raise ValueError("No opponent can contest this raise")

        player = self.players[seat]
        maximum = player.bet_this_round + player.stack
        if amount <= self.current_bet:
            raise ValueError("A raise must exceed the current bet")
        if amount > maximum:
            raise ValueError("Wager exceeds the player's stack")

        raise_size = amount - self.current_bet
        is_short_all_in = amount == maximum and raise_size < self._last_raise_size
        if raise_size < self._last_raise_size and not is_short_all_in:
            raise ValueError(
                f"Minimum raise is {self.current_bet + self._last_raise_size}"
            )

        self._wager(seat, amount)
        self.current_bet = amount
        if not is_short_all_in:
            self._last_raise_size = raise_size
            self._reopen_action_after_wager(seat)
        else:
            # A short all-in raise changes the amount to call, but does not
            # give previously-acting players another turn.
            self._finish_action(seat)

    def call(self, seat: int) -> None:
        """Pay the outstanding bet, or go all-in if the stack is too short."""
        self._validate_turn(seat)
        amount = self._amount_to_call(seat)
        if amount == 0:
            raise ValueError("Nothing to call; use check instead")
        player = self.players[seat]
        contribution = min(player.stack, amount)
        player.stack -= contribution
        player.bet_this_round += contribution
        player.contributed_this_hand += contribution
        player.is_all_in = player.stack == 0
        self.pot += contribution
        self._finish_action(seat)

    def deal_flop(self) -> None:
        """Open the flop after preflop actions finish, including all-in hands."""
        if self.state != HandState.PREFLOP:
            raise ValueError("The flop can only be dealt after preflop")
        if self._pending_players:
            raise ValueError("Preflop betting is not complete")
        # Deal together so a short deck cannot consume only the burn card.
        burn_and_flop = self.deck.deal(4)
        self.board.extend(burn_and_flop[1:])
        self.current_bet = 0
        self._last_raise_size = self.big_blind
        for player in self.players:
            player.bet_this_round = 0
        self.state = HandState.FLOP_BETTING
        self._begin_betting_round(self.dealer_index)

    def deal_turn(self) -> None:
        """Deal the turn after flop betting has finished."""
        self._deal_next_street(HandState.FLOP_BETTING, HandState.TURN_BETTING, 1)

    def deal_river(self) -> None:
        """Deal the river after turn betting has finished."""
        self._deal_next_street(HandState.TURN_BETTING, HandState.RIVER_BETTING, 1)

    def showdown(self) -> list[int]:
        """Evaluate active hands, distribute pots, and complete the hand."""
        if self.state != HandState.RIVER_BETTING:
            raise ValueError("Showdown requires completed river betting")
        if self._pending_players:
            raise ValueError("River betting is not complete")
        self._settle_showdown()
        return self.winner_indices[:]

    def _validate_turn(self, seat: int) -> None:
        if self.state not in (
            HandState.PREFLOP,
            HandState.FLOP_BETTING,
            HandState.TURN_BETTING,
            HandState.RIVER_BETTING,
        ):
            raise ValueError("No supported betting round is in progress")
        if type(seat) is not int or not 0 <= seat < len(self.players):
            raise ValueError("Seat must be a valid player index")
        if seat != self.current_player_index:
            raise ValueError("It is not this player's turn")
        player = self.players[seat]
        if not player.is_active or player.is_all_in:
            raise ValueError("This player cannot act")

    def _amount_to_call(self, seat: int) -> int:
        active_players = [player for player in self.players if player.is_active]
        can_act = [player for player in active_players if not player.is_all_in]
        target = self.current_bet
        if len(can_act) == 1:
            # With only all-in opponents, match actual chips, not a short BB's
            # nominal blind amount. There is nobody to contest the excess.
            target = max(player.bet_this_round for player in active_players)
        return max(0, target - self.players[seat].bet_this_round)

    def _validate_wager_amount(self, amount: int) -> None:
        if type(amount) is not int or amount <= 0:
            raise ValueError("Wager amount must be a positive integer")

    def _wager(self, seat: int, amount: int) -> None:
        player = self.players[seat]
        chips_to_add = amount - player.bet_this_round
        if chips_to_add > player.stack:
            raise ValueError("Wager exceeds the player's stack")
        player.stack -= chips_to_add
        player.bet_this_round = amount
        player.contributed_this_hand += chips_to_add
        player.is_all_in = player.stack == 0
        self.pot += chips_to_add

    def _actable_player_count(self) -> int:
        return sum(
            player.is_active and not player.is_all_in for player in self.players
        )

    def _reopen_action_after_wager(self, seat: int) -> None:
        self._pending_players = {
            other_seat
            for other_seat, player in enumerate(self.players)
            if player.is_active and not player.is_all_in and other_seat != seat
        }
        self._select_next_actor(seat)


    def _begin_betting_round(self, start_after: int) -> None:
        self._pending_players = {
            seat for seat, player in enumerate(self.players)
            if player.is_active and not player.is_all_in
        }
        self._select_next_actor(start_after)
        self._advance_if_round_complete()

    def _select_next_actor(self, start_after: int) -> None:
        can_act = [
            seat for seat, player in enumerate(self.players)
            if player.is_active and not player.is_all_in
        ]
        if len(can_act) == 1 and self._amount_to_call(can_act[0]) == 0:
            self._pending_players.clear()
        self.current_player_index = None
        for offset in range(1, len(self.players) + 1):
            seat = (start_after + offset) % len(self.players)
            if seat in self._pending_players:
                self.current_player_index = seat
                break

    def _finish_action(self, seat: int) -> None:
        self._pending_players.remove(seat)
        self._select_next_actor(seat)
        self._advance_if_round_complete()

    def _advance_if_round_complete(self) -> None:
        if self._pending_players:
            return
        if self.state == HandState.PREFLOP:
            self.deal_flop()
        elif self.state == HandState.FLOP_BETTING:
            self.deal_turn()
        elif self.state == HandState.TURN_BETTING:
            self.deal_river()
        elif self.state == HandState.RIVER_BETTING:
            self._settle_showdown()

    def _next_active_seat(self, seat: int) -> int:
        """Find the next player in this hand, wrapping around the table."""
        for offset in range(1, len(self.players) + 1):
            next_seat = (seat + offset) % len(self.players)
            if self.players[next_seat].is_active:
                return next_seat
        raise ValueError("No active players")

    def _post_blind(self, seat: int, amount: int) -> None:
        player = self.players[seat]
        contribution = min(player.stack, amount)
        player.stack -= contribution
        player.bet_this_round += contribution
        player.contributed_this_hand += contribution
        self.pot += contribution
        player.is_all_in = player.stack == 0

    def _deal_next_street(
        self, expected_state: HandState, next_state: HandState, cards: int
    ) -> None:
        if self.state != expected_state:
            raise ValueError("The next street cannot be dealt yet")
        if self._pending_players:
            raise ValueError("Betting is not complete")
        burn_and_cards = self.deck.deal(cards + 1)
        self.board.extend(burn_and_cards[1:])
        self.current_bet = 0
        self._last_raise_size = self.big_blind
        for player in self.players:
            player.bet_this_round = 0
        self.state = next_state
        self._begin_betting_round(self.dealer_index)

    def _settle_folded_hand(self) -> None:
        winner = next(
            seat for seat, player in enumerate(self.players) if player.is_active
        )
        self.players[winner].stack += self.pot
        self.winner_indices = [winner]
        self.pot = 0
        for player in self.players:
            player.is_all_in = False
        self.state = HandState.COMPLETE

    def _settle_showdown(self) -> None:
        self._refund_uncalled_excess()
        pots = self._build_side_pots()
        self.winner_indices = []

        for pot_amount, eligible_seats in pots:
            rankings = {
                seat: evaluate(self.players[seat].hole_cards + self.board)
                for seat in eligible_seats
            }
            best_rank = max(rankings.values())
            winners = [seat for seat, rank in rankings.items() if rank == best_rank]
            self._award_split_pot(pot_amount, winners)
            self.winner_indices.extend(seat for seat in winners if seat not in self.winner_indices)

        self.pot = 0
        self.state = HandState.COMPLETE
        self.current_player_index = None
        for player in self.players:
            player.is_all_in = False

    def _refund_uncalled_excess(self) -> None:
        """Return chips no opponent could match before building side pots."""
        for seat, player in enumerate(self.players):
            if not player.is_active or player.contributed_this_hand == 0:
                continue
            opponent_contributions = [
                other.contributed_this_hand
                for other_seat, other in enumerate(self.players)
                if other_seat != seat
            ]
            max_opponent = max(opponent_contributions, default=0)
            refund = max(0, player.contributed_this_hand - max_opponent)
            if refund:
                player.stack += refund
                player.contributed_this_hand -= refund
                self.pot -= refund

    def _build_side_pots(self) -> list[tuple[int, list[int]]]:
        levels = sorted({
            player.contributed_this_hand
            for player in self.players
            if player.contributed_this_hand > 0
        })
        pots = []
        previous_level = 0
        for level in levels:
            contributors = [
                player for player in self.players
                if player.contributed_this_hand >= level
            ]
            amount = (level - previous_level) * len(contributors)
            eligible = [
                seat for seat, player in enumerate(self.players)
                if player.is_active and player.contributed_this_hand >= level
            ]
            if amount:
                if eligible:
                    pots.append((amount, eligible))
                elif pots:
                    # Folded players can leave dead money above every active
                    # player's contribution; award that layer with the last
                    # contested pot instead of dropping it.
                    last_amount, last_eligible = pots[-1]
                    pots[-1] = (last_amount + amount, last_eligible)
            previous_level = level
        return pots

    def _award_split_pot(self, amount: int, winners: list[int]) -> None:
        share, remainder = divmod(amount, len(winners))
        for seat in winners:
            self.players[seat].stack += share
        for seat in sorted(winners)[:remainder]:
            self.players[seat].stack += 1
