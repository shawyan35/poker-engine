# Agent Instructions

## Project overview

This repository contains a Python poker engine. The package source lives under
`src/poker/`.

## Working guidelines

- Read the relevant existing code before making changes.
- Keep changes focused on the requested task.
- Preserve the public behavior of existing game, player, and CLI APIs unless a
  change is explicitly requested.
- Prefer small, clear functions and descriptive names.
- Keep poker rules and state transitions deterministic and easy to test.
- Avoid adding dependencies unless they are necessary and approved.

## Repository structure

- `src/poker/game.py` — game state and game flow
- `src/poker/player.py` — player behavior and state
- `src/poker/cli.py` — command-line interface
- `pyproject.toml` — package/build configuration

## Verification

After making changes:

1. Run the relevant tests, if present.
2. Exercise the affected CLI or Python API when practical.
3. Check for syntax errors and unintended changes.
4. Summarize what changed and what verification was performed.

## Style

- Follow the existing project style.
- Use standard Python formatting and type hints where they improve clarity.
- Add or update tests when behavior changes.
- Document non-obvious poker rules or state-management decisions near the
  code that implements them.

## User-facing changes

When changing CLI behavior, update the relevant documentation and keep error
messages concise and actionable.
