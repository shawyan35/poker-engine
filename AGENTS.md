# Agent Instructions

## Project and goal

This repository is a Python poker engine being developed into a playable
online multiplayer Texas Hold'em game using play chips. The planned direction
is to build a correct engine first, then add a backend, private rooms,
real-time multiplayer, a browser interface, and deployment. No web framework
has been selected yet.

The package source lives under `src/poker/`.

## Working with the learner

The user is a student learning Python and software engineering. For each
feature:

1. Explain the expected behavior, design, and affected files before
   implementing it.
2. Implement one bounded piece with meaningful tests.
3. Walk through the actual changes, including unfamiliar syntax, state changes,
   and edge cases.
4. Explain what the tests establish and what remains unverified.
5. Check understanding with a short explanation, prediction, or small coding
   exercise.
6. Stop before the next feature until the user confirms understanding.

Avoid large unexplained rewrites, unrelated refactors, and building the whole
project at once. Do not commit, push, merge, or deploy unless explicitly asked.
Preserve existing local changes.

## Engineering guidelines

- Read the relevant existing code before making changes.
- Keep changes focused on the requested task.
- Preserve public game, player, evaluator, and CLI behavior unless a change is
  explicitly requested.
- Prefer small, clear functions and descriptive names.
- Keep poker rules and state transitions deterministic and easy to test.
- Avoid adding dependencies unless necessary and approved.
- Use standard Python formatting and type hints where they improve clarity.
- Add or update tests when behavior changes.
- Document non-obvious poker rules or state-management decisions near the
  implementing code.
- When changing CLI behavior, update relevant documentation and keep errors
  concise and actionable.

## Repository structure

- `src/poker/card.py` — `Card` dataclass, `Rank`, and `Suit`
- `src/poker/deck.py` — deck creation, shuffling, and dealing
- `src/poker/evaluator.py` — poker hand ranking and tiebreakers
- `src/poker/montecarlo.py` — board simulation for two known hands
- `src/poker/cli.py` — terminal interface for simulations
- `src/poker/player.py` — player stack, activity, contributions, all-in state,
  and hole cards
- `src/poker/game.py` — game state and hand management
- `tests/` — card, deck, evaluator, and simulation tests
- `pyproject.toml` — package/build configuration

## Verification

After making changes:

1. Run the relevant tests, if present. The current checkout requires
   `PYTHONPATH=src python3 -m pytest` unless the package is installed.
2. Exercise the affected CLI or Python API when practical.
3. Check for syntax errors and unintended changes.
4. Summarize what changed, what the tests establish, and what remains
   unverified.

## Temporary progress notes

Put verified progress, current findings, open questions, and handoff notes in
`PROJECT_HANDOFF.md`. Keep this file focused on durable instructions and
learning preferences rather than session-specific status.
