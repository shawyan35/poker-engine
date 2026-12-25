# Project Handoff

## Verified current state — 2026-12-13

- The repository is a Python package under `src/poker/`.
- `src/poker/game.py` has uncommitted local changes. Existing local changes
  were preserved.
- `Game` currently has `board`, `dealer_index`, `small_blind=5`, and
  `big_blind=10`.
- `Game.add_player()` currently requires a minimum stack of 20 big blinds
  (200 chips with the current blind values).
- `Game.start_hand()` currently requires at least two players with positive
  stacks, creates and shuffles a fresh deck, clears the board, resets the pot
  and current bet, and resets each player's hand-related fields.
- Players with zero chips are marked inactive by `start_hand()`; existing
  players with positive stacks do not need to meet the joining buy-in again.
- `Player.hole_cards` is now annotated as `list[Card]`.
- `start_hand()` deals two cards to each active player, leaves players with
  zero chips without hole cards, and sets the state to `HandState.PREFLOP`.
- `start_hand()` now posts blinds, tracks their seat indices, and selects the
  first preflop actor after the big blind, skipping inactive/all-in players.
- The configured button is used for the first hand (or the next funded seat
  if that seat is broke). Subsequent completed hands move the button to the
  next funded seat, wrapping around. Seat order follows `players` list order;
  busted players remain in their seats.
- Heads-up: the button posts the small blind and normally acts first preflop.
  When transitioning to heads-up, the next funded seat after the previous big
  blind becomes the new big blind, avoiding consecutive big blinds for a
  surviving player.
- Blinds transfer `min(stack, blind)` chips to the pot and round contribution;
  players with no remaining chips are all-in but remain active in the hand.
  `current_bet` is the nominal big blind even when it is posted short.
- `current_player_index` is optional. It is `None` before a hand and when
  no betting decision is needed (all players all-in, or the sole player with
  chips already covers the opponents' contributions). Runout/refunds are not
  implemented yet.
- Cards are dealt clockwise from the first active seat after the button.
- Active hands cannot restart. `HandState.COMPLETE` and an empty pot are
  required for a subsequent start. No production payout/completion method
  exists yet: rotation tests explicitly simulate settlement and completion.
- `call(seat)` and `check(seat)` enforce turn order in `PREFLOP` and
  `FLOP_BETTING`. Calls pay only the outstanding contribution, capped by the
  player's remaining stack. Checking while owing chips is rejected; calling
  when nothing is owed is rejected with guidance to check.
- `_pending_players` is a per-game set of seat indices that still owe an
  action. Posting the big blind does not count as taking a turn, so matching
  everyone's contributions does not skip the big blind's check option.
- After the last preflop call/check, `deal_flop()` runs automatically. It burns
  one card, adds three board cards, resets `current_bet` and all round
  contributions, preserves stacks/pot/hole cards/all-in flags, enters
  `FLOP_BETTING`, and selects the first eligible actor clockwise from the
  button. Heads-up, this is the non-button player if able to act.
- When blind posting leaves no decisions, `start_hand()` still leaves the
  game in `PREFLOP` with no actor. Call `deal_flop()` explicitly in that case.
  The method rejects early or repeated flop deals.
- All-in players remain in the hand but owe no actions. When only one player
  has chips, they call only the actual outstanding contribution; a lone player
  who already covers the opponents does not get a meaningless check turn.
- Flop checks are supported and must go around the table. When everybody
  checks, the actor becomes `None` and the state stays `FLOP_BETTING`;
  turn/river advancement is not implemented. Bet/raise/fold actions remain
  implemented for the currently supported preflop/flop betting rounds.
- `fold(seat)` removes a player from the hand and moves to `SHOWDOWN` when
  only one active player remains. Payout and completion are still separate.
- `bet(seat, amount)` starts a postflop bet. The amount is the player's total
  contribution for the street and must meet the big blind minimum.
- `raise_bet(seat, amount)` raises to a total street contribution. Full raises
  update the minimum raise size and reopen action; short all-in raises are
  allowed without reopening action. The name is used because `raise` is a
  Python keyword.
- Turn and river dealing now burn one card each, reset street contributions,
  and start new betting rounds. When no player can act, the game runs out the
  remaining board automatically.
- Completed hands now settle either by fold or showdown. Showdowns compare
  each active player's seven cards, refund uncalled excess, build side pots,
  split tied pots, record `winner_indices`, set `pot` to zero, and enter
  `HandState.COMPLETE`.
- `python -m poker.cli` now launches a local shared-screen terminal game for
  2-6 players. It prompts for fold/check/call/bet/raise actions and reveals
  the completed hand and final stacks. The previous equity prompt remains
  available through `simulation_main()`.
- `tests/test_game.py` covers dealing, positions, rotation, chip conservation,
  custom/short blinds, all-in actor selection, and restart protection.
- `tests/test_betting.py` covers call accounting, the big blind's action,
  turn validation, short/all-in calls, flop order and burn/deal behavior,
  round resets, explicit no-action transitions, and checking around the flop.
- The evaluator tests include negative assertions that compare the full result
  tuple to a `HandRank` instead of checking `result[0]`; they pass, but those
  assertions are weaker than the positive assertions.
- The evaluator still needs targeted review for multiple full-house choices and
  three-pair two-pair kicker selection.

## Test results

Command:

```text
PYTHONPATH=src python3 -m pytest
```

Latest result: 111 tests passed in 0.41 seconds, including the terminal action
helpers in addition to street progression, fold settlement, showdown, ties,
refunds, and side-pot cases. Command:
`PYTHONPATH=src python3 -m pytest -q`.
`git diff --check` passed. The simulation test is probabilistic; this run does
not establish evaluator correctness for the previously identified edge cases.

The plain `python -m pytest` command could not run because this environment has
no `python` executable. Running `python3 -m pytest` without `PYTHONPATH=src`
collected four import errors because the package is not installed and `poker`
is not on the import path.

## Open questions

- How should bet/raise/fold actions extend the call/check API, including
  minimum raises and reopening action after short all-ins?
- How will payouts and uncalled-bet refunds settle the pot and mark a hand
  `COMPLETE`, including hands that end without showdown?
- How should side pots and automatic board runouts work when no player can act?
- Per-hand contribution totals are not tracked yet. Side pots and uncalled
  excess blinds still require accounting/refunds before payouts are possible.
  Current tests establish chip conservation, not correct pot distribution.
- Table capacity and joining/leaving during a hand need validation. The current
  moving-button policy skips broke seats; dead-button tournament rules and
  removing seats from the list are not implemented.

## Learning progress and next discussion

The user correctly explained that three players receiving two cards each leave
46 cards in the deck. They then authorized blind posting/button rotation.

The user understood that round contributions reset while the accumulated pot
remains, then asked to complete the remaining engine in one pass.

This step adds turn/river progression, automatic all-in runouts, showdown
evaluation, fold completion, refunds, and side-pot settlement in `game.py`,
with action and settlement tests in `tests/test_betting.py` and
`tests/test_settlement.py`.

The next work is product-facing: a playable game loop/API, room management,
multiplayer transport, browser UI, and deployment. Evaluator edge cases for
multiple full houses and three-pair kicker selection still need targeted
review. The terminal game is now the first playable interface; its actions
are currently controlled locally from one shared screen.
