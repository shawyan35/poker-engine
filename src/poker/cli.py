from poker.card import Card, Rank, Suit
from poker.game import Game, HandState
from poker.montecarlo import simulate


def parse_card(card_str: str) -> Card:

    RANKS = {"2" : Rank.TWO, "3" : Rank.THREE, "4" : Rank.FOUR, "5" : Rank.FIVE, "6" : Rank.SIX, "7" : Rank.SEVEN, "8" : Rank.EIGHT, "9" : Rank.NINE, "10" : Rank.TEN, "J" : Rank.JACK, "Q" : Rank.QUEEN, "K" : Rank.KING, "A" : Rank.ACE}
    SUITS = {"h" : Suit.HEART, "d" : Suit.DIAMOND, "s" : Suit.SPADE, "c" : Suit.CLUB}

    try:
        rank = RANKS[card_str[:-1]]
        suit = SUITS[card_str[-1]]
        
        return Card(rank, suit)

    except (IndexError, KeyError):
        raise ValueError(f"Invalid Card {card_str}")

def parse_hand(hand_str: str) -> list[Card]:
    cards = []
    current_card = ""
    
    for char in hand_str:
        current_card += char
        if char.islower():
            cards.append(parse_card(current_card))
            current_card = ""

    return cards

def _read_integer(prompt: str, default: int, minimum: int | None = None) -> int:
    while True:
        answer = input(f"{prompt} [{default}]: ").strip()
        if not answer:
            return default
        try:
            value = int(answer)
        except ValueError:
            print("Please enter a whole number.")
            continue
        if minimum is not None and value < minimum:
            print(f"Please enter a number of at least {minimum}.")
            continue
        return value


def _format_cards(cards: list[Card]) -> str:
    return " ".join(str(card) for card in cards) or "-"


def _print_table(game: Game, reveal_hole_cards: bool = False) -> None:
    print(f"\n{game.state.value.upper()} | Pot: {game.pot} | Current bet: {game.current_bet}")
    print(f"Board: {_format_cards(game.board)}")
    for seat, player in enumerate(game.players):
        if reveal_hole_cards or seat == game.current_player_index:
            cards = _format_cards(player.hole_cards)
        else:
            cards = "?? ??" if player.hole_cards else "-"
        status = "active" if player.is_active else "folded"
        if player.is_all_in:
            status = "all-in"
        marker = " <- acting" if seat == game.current_player_index else ""
        print(f"Player {seat}: stack={player.stack}, cards={cards}, {status}{marker}")


def _prompt_action(game: Game, seat: int) -> str:
    player = game.players[seat]
    amount_to_call = max(0, game.current_bet - player.bet_this_round)
    if amount_to_call:
        options = "fold, call, raise AMOUNT"
        print(f"Player {seat} owes {amount_to_call}. Options: {options}")
    else:
        options = "fold, check, bet AMOUNT"
        print(f"Player {seat} owes nothing. Options: {options}")
    return input("> ").strip().lower()


def _apply_action(game: Game, seat: int, command: str) -> None:
    parts = command.split()
    if not parts:
        raise ValueError("Enter an action.")

    action = parts[0]
    if action in {"f", "fold"} and len(parts) == 1:
        game.fold(seat)
    elif action in {"c", "call"} and len(parts) == 1:
        game.call(seat)
    elif action in {"k", "check"} and len(parts) == 1:
        game.check(seat)
    elif action in {"b", "bet"} and len(parts) == 2:
        game.bet(seat, int(parts[1]))
    elif action in {"r", "raise"} and len(parts) == 2:
        game.raise_bet(seat, int(parts[1]))
    else:
        raise ValueError("Use fold, check, call, bet AMOUNT, or raise AMOUNT.")


def play_game() -> None:
    """Run a local, turn-by-turn Hold'em table in the terminal."""
    print("Poker Engine - local Texas Hold'em")
    print("This is a shared-screen table: each seat is controlled from this terminal.")

    game = Game()
    player_count = _read_integer("Number of players (2-6)", 2, 2)
    if player_count > 6:
        print("This demo table supports at most 6 players.")
        return
    starting_stack = _read_integer("Starting stack", 20 * game.big_blind, 20 * game.big_blind)
    for _ in range(player_count):
        game.add_player(starting_stack)

    while True:
        try:
            game.start_hand()
        except ValueError as error:
            print(f"Cannot start another hand: {error}")
            return

        while game.state != HandState.COMPLETE:
            _print_table(game)
            seat = game.current_player_index
            if seat is None:
                print("No player can act; the board will run out automatically.")
                break
            try:
                _apply_action(game, seat, _prompt_action(game, seat))
            except (ValueError, IndexError) as error:
                print(f"Invalid action: {error}")

        _print_table(game, reveal_hole_cards=True)
        print(f"Winner(s): {game.winner_indices}")
        print("Final stacks:", [player.stack for player in game.players])
        if input("Press Enter for another hand, or q to quit: ").strip().lower() == "q":
            return


def simulation_main():
    hand1 = input("Enter your hand. e.g. Ah5c -> Ace of Hearts, Five of Clubs: ")
    hand1 = parse_hand(hand1)

    hand2 = input("Enter your hand. e.g. 10sJd -> Ten of Spades, Jack of Diamonds: ")
    hand2 = parse_hand(hand2)

    board = input("Enter the board. If preflop, do nothing and press enter: ")
    board = parse_hand(board)

    num_sims = input("Enter number of simulations (default 10000): ")
    num_sims = int(num_sims) if num_sims else 10000 

    result = simulate(hand1, hand2, board, num_sims)
    print(f"Hand 1: {round(result[0], 2)}%")
    print(f"Hand 2: {round(result[1], 2)}%")
    print(f"Ties:   {round(result[2], 2)}%")


def main():
    """Keep the original equity-simulation function available to imports."""
    simulation_main()

if __name__ == "__main__":
    try:
        play_game()
    except EOFError:
        print("\nGoodbye.")
