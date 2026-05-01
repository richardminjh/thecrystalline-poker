# TheCrystalline Project Overview

## Goal

Build and harden TheCrystalline, a 6-max No-Limit Texas Hold'em bot for the
Fullhouse Hackathon 2026. The active package is `bot2`, and the submission
artifact is generated as a single-file `submission/bot.py`.

## Active Direction

New bot work should stay focused on the active implementation and its direct
testing/packaging surface:

- `bot2/`
- `tests/bot2/`
- `tests/test_compliance.py`
- `harness/` files that directly exercise `bot2`
- `docs/specs/2026-04-25-rewrite.md`
- `docs/kb/` or `docs/decisions/`

## Engine Contract

The submitted artifact is one file named `bot.py` containing:

```python
def decide(game_state: dict) -> dict:
    ...
```

Valid actions are:

- `{"action": "fold"}`
- `{"action": "check"}`
- `{"action": "call"}`
- `{"action": "raise", "amount": <int total bet>}`
- `{"action": "all_in"}`

The engine gives each decision 2 seconds, 256 MB RAM, 0.5 CPU, no network, and
no runtime file I/O. Allowed third-party libraries are `eval7`, `numpy`,
`scipy`, and `treys`.

## Architecture

1. `bot2/decide.py` wraps the whole pipeline in `try/except`, maintains
   in-match opponent state, dispatches by street, and converts policy
   `Decision` objects into legal engine actions.
2. `bot2/context.py` normalizes raw engine state into `HandContext`.
3. `bot2/preflop.py` uses hand-key ranges from `bot2/ranges.py`.
4. `bot2/postflop.py` estimates equity with `bot2/equity.py`, narrows villain
   ranges through `bot2/opponent/range_inference.py`, and applies a commitment
   cap.
5. `bot2/opponent/` tracks raw stats, Bayesian profiles, and detected patterns.

The policy is intentionally conservative: make strong default decisions, apply
bounded opponent adjustments, and preserve sandbox safety before adding new
complexity.

## Current Validation Focus

- Run the bot2 test suite and sandbox compliance before any submission claim.
- Build and smoke-test `submission/bot.py` as the actual artifact.
- Use `docs/BOT_RESULTS.md` as the benchmark source of truth.
- Use high-fidelity opponents only for local evaluation; never import them into
  the submitted bot.

## Success Criteria

- `tests/bot2/test_*.py` all pass under `.venv/bin/python`.
- `tests/test_compliance.py` passes for `bot2`.
- Generated `submission/bot.py` runs in `fullhouse-engine/sandbox/match.py`.
- 6-max reference sweep over 50+ seeds has positive mean chip delta, low bust
  rate, no invalid actions, no exceptions, and p99 decision latency below
  200 ms.
