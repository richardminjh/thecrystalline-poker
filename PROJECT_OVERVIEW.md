# Project Overview

## Goal

Build and harden `bot2`, a 6-max No-Limit Texas Hold'em bot for the Fullhouse
Hackathon 2026. The bot must maximize chip EV across 200-hand matches while
respecting the engine sandbox constraints.

## Active Direction

`bot2` is a deliberate rewrite of the earlier hackathon prototype. The old
`bot/` implementation, archived champion, Ralph loop, and generated progress
logs are no longer part of the project. New work should land in one of:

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

The pattern/deviation modules exist, but postflop exploit wiring is still a
known open implementation item.

## Build Phases

1. **Foundation complete:** context builder, street tagging, ranges, equity,
   preflop/postflop policies, safety fallback.
2. **Bot2 hardening:** compliance checks target bot2, one-file submission build
   exists, and sandbox smoke matches pass.
3. **Exploit integration:** wire detected patterns into preflop/postflop policy
   with conservative sample gates.
4. **Tournament validation:** run multi-seed 6-max sweeps and bust audits against
   reference and adversary bots.
5. **Submission:** generate `submission/bot.py`, smoke-test it in the engine,
   profile latency and memory, then submit the generated file.

## Success Criteria

- `tests/bot2/test_*.py` all pass under `.venv/bin/python`.
- `tests/test_compliance.py` passes for `bot2`.
- Generated `submission/bot.py` runs in `fullhouse-engine/sandbox/match.py`.
- 6-max reference sweep over 50+ seeds has positive mean chip delta, low bust
  rate, no invalid actions, no exceptions, and p99 decision latency below
  200 ms.
