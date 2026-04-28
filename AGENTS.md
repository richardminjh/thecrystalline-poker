# AGENTS.md — Poker Solver

Operating instructions for Codex sessions in this repo.

## Scope

The active bot is `bot2`. The old `bot/` prototype and Ralph-loop artifacts are
retired. New bot work should touch only:

- `bot2/`
- `tests/bot2/`
- `tests/test_compliance.py`
- `harness/` tools that directly test or package `bot2`
- `docs/specs/2026-04-25-rewrite.md`
- `docs/kb/` and `docs/decisions/`

If a change needs a different area, update the docs first.

## Engine README Check

Re-fetch the engine README at the start of every coding session:

```bash
curl -s https://raw.githubusercontent.com/uzlez/fullhouse-engine/main/README.md > /tmp/fullhouse-readme-$(date +%Y%m%d).md
diff /tmp/fullhouse-readme-$(date +%Y%m%d).md fullhouse-engine/README.md || echo "README CHANGED — reconcile before coding"
```

Last checked in this cleanup: 2026-04-28.

## Hard Rules

- Interface is exactly `def decide(game_state: dict) -> dict`.
- Return only `fold`, `check`, `call`, `raise` with total `amount`, or `all_in`.
- Stay under the engine's 2-second wall-clock limit; target p99 < 200 ms.
- Stay under 256 MB RAM.
- No network calls.
- No runtime file I/O in the submitted bot.
- Runtime third-party imports are limited to `eval7`, `numpy`, `scipy`, and
  `treys`.
- `decide()` must catch failures and return a valid action.

## Submission Packaging

`bot2/bot.py` is a local repo loader. The hackathon submission must be a single
file. Build it with:

```bash
.venv/bin/python harness/build_submission.py
```

Then smoke-test the generated artifact:

```bash
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/template/bot.py --hands 20 --json
```

## Required Verification

Before claiming a bot change is ready:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
.venv/bin/python tests/test_compliance.py
.venv/bin/python harness/build_submission.py
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

For strategy changes, also run a multi-seed 6-max sweep:

```bash
.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  fullhouse-engine/bots/shark/bot.py \
  fullhouse-engine/bots/aggressor/bot.py \
  fullhouse-engine/bots/mathematician/bot.py \
  fullhouse-engine/bots/template/bot.py \
  fullhouse-engine/bots/ref_bot_2/bot.py \
  --seeds 10 --hands 200
```

## Documentation

The active design spec is `docs/specs/2026-04-25-rewrite.md`. Non-trivial
architecture or strategy decisions go in `docs/decisions/DECISION_LOG.md`.
Strategy concepts belong in `docs/kb/poker-strategy-kb.md`.
