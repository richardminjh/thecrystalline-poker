# Poker Solver

Bot rewrite for the Fullhouse Hackathon 2026. The active implementation is
`bot2/`; legacy v1 code and the old Ralph-loop artifacts have been removed.

## Current Source Of Truth

- Engine contract: `fullhouse-engine/README.md`
- Bot design: `docs/specs/2026-04-25-rewrite.md`
- Strategy notes: `docs/kb/poker-strategy-kb.md`
- Submission entrypoint during development: `bot2/bot.py`
- Generated one-file submission: `submission/bot.py`

The engine accepts one file named `bot.py` exposing:

```python
def decide(game_state: dict) -> dict:
    ...
```

`bot2/bot.py` is convenient for local repo-based testing. Before submitting,
build the self-contained one-file artifact with `harness/build_submission.py`.

## Setup

Use the project virtualenv. The default Homebrew `python3` may be too new and
may not have `eval7`.

```bash
.venv/bin/python --version
.venv/bin/python - <<'PY'
import eval7, numpy, scipy, treys
print("runtime ok")
PY
```

If the engine clone is missing:

```bash
git clone https://github.com/uzlez/fullhouse-engine.git
```

## Common Commands

```bash
# Bot2 unit suite; pytest is not required.
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done

# Sandbox compliance checks for bot2.
.venv/bin/python tests/test_compliance.py

# Single heads-up smoke match.
.venv/bin/python fullhouse-engine/sandbox/match.py \
  bot2/bot.py fullhouse-engine/bots/shark/bot.py --hands 200

# Tournament-shaped 6-max table.
.venv/bin/python harness/arena_6max.py \
  bot2/bot.py \
  fullhouse-engine/bots/shark/bot.py \
  fullhouse-engine/bots/aggressor/bot.py \
  fullhouse-engine/bots/mathematician/bot.py \
  fullhouse-engine/bots/template/bot.py \
  fullhouse-engine/bots/ref_bot_2/bot.py \
  --hands 200 --seed 42

# Multi-seed 6-max sweep.
.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  fullhouse-engine/bots/shark/bot.py \
  fullhouse-engine/bots/aggressor/bot.py \
  fullhouse-engine/bots/mathematician/bot.py \
  fullhouse-engine/bots/template/bot.py \
  fullhouse-engine/bots/ref_bot_2/bot.py \
  --seeds 10 --hands 200

# Build and smoke-test the one-file submission artifact.
.venv/bin/python harness/build_submission.py
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/template/bot.py --hands 20 --json
```

## Repository Layout

```text
bot2/                  active bot package
  bot.py               local loader for engine-style tests
  decide.py            decide(game_state) entrypoint and per-match state
  context.py           normalized engine state
  preflop.py           preflop policy
  postflop.py          range/equity postflop policy and commitment cap
  ranges.py            hand-key utilities and preflop ranges
  equity.py            eval7 Monte Carlo equity
  opponent/            stats, Bayesian profiles, range inference, patterns

harness/
  build_submission.py  creates single-file submission/bot.py
  arena.py             heads-up in-process match runner
  arena_6max.py        2-9 player in-process table runner
  tournament_runner.py multi-seed 6-max reporting
  diagnose_losses.py   worst-hand summaries
  bust_audit.py        bust categorization
  match_log.py         logged match driver
  opp_bots/            adversary/reference-style bots

tests/
  bot2/                script-style unit/integration tests
  test_compliance.py   sandbox-contract checks for bot2

docs/
  specs/2026-04-25-rewrite.md
  kb/
  decisions/
```

## Non-Negotiable Engine Constraints

- No network calls.
- No runtime file I/O inside the submitted bot.
- Runtime imports must stay within stdlib plus `eval7`, `numpy`, `scipy`, and
  `treys`.
- `decide()` must catch failures and return a valid action.
- Target p99 latency below 200 ms, despite the engine's 2-second hard timeout.

Run `tests/test_compliance.py` and at least one engine match before claiming a
bot change is done.
