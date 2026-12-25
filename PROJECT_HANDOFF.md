# Project Handoff

## Verified current state — 2026-12-25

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
  chips already covers the opponents' contributions).
- Cards are dealt clockwise from the first active seat after the button.
- Active hands cannot restart. `HandState.COMPLETE` and an empty pot are
  required for a subsequent start. Completed hands settle by fold or showdown.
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
- When blind posting or a later street leaves no decisions, the game runs out
  the remaining board automatically and settles the hand.
- All-in players remain in the hand but owe no actions. When only one player
  has chips, they call only the actual outstanding contribution; a lone player
  who already covers the opponents does not get a meaningless check turn.
- Flop, turn, and river checks are supported and advance the street when
  everyone has acted. Bet/raise/fold actions work on all betting streets.
- `fold(seat)` removes a player from the hand and immediately awards the pot
  when only one active player remains.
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
- `src/poker/room.py` now provides the first server-facing boundary. A `Room`
  owns one `Game`, maps stable player IDs to seats, routes actions by player
  ID, and produces JSON-ready public state with opponent hole cards hidden
  during an active hand.
- `src/poker/api.py` now provides a dependency-free `RoomService` and a small
  standard-library HTTP adapter. It supports room creation, joining, starting
  hands, retrieving filtered state, and submitting actions. Run it with
  `PYTHONPATH=src python3 -m poker.api`.
- `src/poker/realtime.py` now provides a WebSocket hub using the `websockets`
  dependency. Clients create/join rooms, start hands, and send actions over a
  persistent connection. Successful changes broadcast viewer-specific state;
  invalid messages return an error only to the sender. Run it with
  `PYTHONPATH=src python3 -m poker.realtime`.
- `src/poker/web/` now contains a dependency-free browser table (`index.html`,
  `style.css`, and `app.js`) that connects to the WebSocket hub, renders room
  state, hides opponents' cards, and sends poker actions from buttons.
- `tests/test_game.py` covers dealing, positions, rotation, chip conservation,
  custom/short blinds, all-in actor selection, and restart protection.
- `tests/test_betting.py` covers call accounting, the big blind's action,
  turn validation, short/all-in calls, flop order and burn/deal behavior,
  round resets, explicit no-action transitions, and checking around the flop.
- Evaluator tests now cover the higher-trips full-house choice and the highest
  two pairs plus kicker when three pairs are present.

## Test results

Command:

```text
PYTHONPATH=src python3 -m pytest
```

Latest result: 124 tests passed in 0.41 seconds, including WebSocket join,
broadcast, action, and pre-join authorization tests in addition to API room creation,
state filtering, action routing, and unknown-room handling in addition to room
identity, turn authorization, card privacy, and join restrictions in addition to
evaluator edge cases, terminal action helpers, street progression, fold
settlement, showdown, ties, refunds, and side-pot cases. Command:
`PYTHONPATH=src python3 -m pytest -q`.
`git diff --check` passed. The simulation test is probabilistic.

The plain `python -m pytest` command could not run because this environment has
no `python` executable. Running `python3 -m pytest` without `PYTHONPATH=src`
collected four import errors because the package is not installed and `poker`
is not on the import path.

## Open questions

- Table capacity and joining/leaving during a hand need validation. The current
  moving-button policy skips broke seats; dead-button tournament rules and
  removing seats from the list are not implemented.

## Learning progress and next discussion

The user correctly explained that three players receiving two cards each leave
46 cards in the deck. They then authorized blind posting/button rotation.

The user understood that round contributions reset while the accumulated pot
remains, then asked to complete the remaining engine in one pass.

This step adds evaluator edge-case fixes in `evaluator.py` with deterministic
tests in `tests/test_evaluator.py`.

The next work is product-facing: a server-facing game/API layer, room
management, multiplayer transport, browser UI, and deployment. The terminal
game is the first playable interface; its actions are currently controlled
locally from one shared screen.

The HTTP, WebSocket, and first browser table are now complete as separate local
pieces. The HTTP and WebSocket servers currently have separate in-memory
`RoomService` instances; a unified process/service is needed before production
deployment. Browser visual inspection was unavailable in this environment;
`node --check src/poker/web/app.js` and the full Python suite passed.
