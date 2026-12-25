from dataclasses import dataclass, field

from poker.game import Game, HandState


@dataclass
class RoomPlayer:
    player_id: str
    name: str
    seat: int


@dataclass
class Room:
    """Own one server-side game and the identities seated at its table."""

    room_id: str
    max_players: int = 6
    game: Game = field(default_factory=Game)
    players: dict[str, RoomPlayer] = field(default_factory=dict)

    def add_player(self, player_id: str, name: str, stack: int = 200) -> int:
        if not player_id:
            raise ValueError("Player ID cannot be empty")
        if player_id in self.players:
            raise ValueError("Player is already in this room")
        if len(self.players) >= self.max_players:
            raise ValueError("Room is full")
        if self.game.state not in (HandState.DEALING, HandState.COMPLETE):
            raise ValueError("Players cannot join during a hand")

        self.game.add_player(stack)
        seat = len(self.game.players) - 1
        self.players[player_id] = RoomPlayer(player_id, name, seat)
        return seat

    def start_hand(self) -> None:
        self.game.start_hand()

    def apply_action(self, player_id: str, action: str, amount: int | None = None) -> dict:
        participant = self._get_player(player_id)
        if self.game.current_player_index != participant.seat:
            raise ValueError("It is not this player's turn")

        if action == "fold":
            self.game.fold(participant.seat)
        elif action == "check":
            self.game.check(participant.seat)
        elif action == "call":
            self.game.call(participant.seat)
        elif action == "bet":
            self._require_amount(action, amount)
            self.game.bet(participant.seat, amount)
        elif action == "raise":
            self._require_amount(action, amount)
            self.game.raise_bet(participant.seat, amount)
        else:
            raise ValueError("Unknown action")

        return self.public_state(player_id)

    def public_state(self, viewer_id: str | None = None) -> dict:
        viewer = self.players.get(viewer_id) if viewer_id is not None else None
        reveal_cards = self.game.state == HandState.COMPLETE
        return {
            "room_id": self.room_id,
            "state": self.game.state.value,
            "pot": self.game.pot,
            "current_bet": self.game.current_bet,
            "board": [str(card) for card in self.game.board],
            "current_player_id": self._player_id_for_seat(
                self.game.current_player_index
            ),
            "your_seat": viewer.seat if viewer else None,
            "winners": [
                self._player_id_for_seat(seat)
                for seat in self.game.winner_indices
            ],
            "players": [
                self._public_player(player, viewer, reveal_cards)
                for player in self.players.values()
            ],
        }

    def _public_player(
        self,
        participant: RoomPlayer,
        viewer: RoomPlayer | None,
        reveal_cards: bool,
    ) -> dict:
        player = self.game.players[participant.seat]
        can_see_cards = reveal_cards or (
            viewer is not None and viewer.seat == participant.seat
        )
        return {
            "player_id": participant.player_id,
            "name": participant.name,
            "seat": participant.seat,
            "stack": player.stack,
            "is_active": player.is_active,
            "is_all_in": player.is_all_in,
            "bet_this_round": player.bet_this_round,
            "amount_to_call": max(0, self.game.current_bet - player.bet_this_round),
            "is_current_player": self.game.current_player_index == participant.seat,
            "hole_cards": [str(card) for card in player.hole_cards]
            if can_see_cards
            else [],
        }

    def _get_player(self, player_id: str) -> RoomPlayer:
        try:
            return self.players[player_id]
        except KeyError as error:
            raise ValueError("Player is not in this room") from error

    def _player_id_for_seat(self, seat: int | None) -> str | None:
        for participant in self.players.values():
            if participant.seat == seat:
                return participant.player_id
        return None

    @staticmethod
    def _require_amount(action: str, amount: int | None) -> None:
        if type(amount) is not int:
            raise ValueError(f"{action} requires an integer amount")
