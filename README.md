# TheCrystalline Poker Bot

TheCrystalline is a 6-max No-Limit Texas Hold'em bot for the Fullhouse
Hackathon 2026 engine. The active implementation lives in `bot2/` and is
packaged into a single-file `submission/bot.py` for the hackathon sandbox.

The bot is designed around conservative preflop ranges, bounded Monte Carlo
equity checks, opponent profiling within the current match, and hard safety
fallbacks so `decide(game_state)` always returns a valid action quickly.

## Current Status

The current submission candidate is `bot2`. Recent validation shows:

- Strong normal-field 6-max results with low bust rates.
- Positive heads-up edge against the local Fullhouse-adapted,
  source-faithful G5 runtime.
- Known high-variance behavior against artificial no-fold Aggressor tables.

See `docs/BOT_RESULTS.md` for the current benchmark report and
`docs/kb/hand-audit-2026-05-01.md` for the final manual loss audit.

## Engine Contract

The engine calls exactly one function:

```python
def decide(game_state: dict) -> dict:
    ...
```

Valid actions are:

```python
{"action": "fold"}
{"action": "check"}
{"action": "call"}
{"action": "raise", "amount": 1200}  # total bet amount
{"action": "all_in"}
```

Submission constraints:

- No network calls.
- No runtime file I/O in the submitted bot.
- Runtime third-party imports are limited to `eval7`, `numpy`, `scipy`, and
  `treys`.
- `decide()` must catch failures and return a valid action.
- Target p99 decision latency is below 200 ms; the engine hard timeout is 2 s.

## Setup

Use the repo virtualenv:

```bash
.venv/bin/python --version
.venv/bin/python - <<'PY'
import eval7, numpy, scipy, treys
print("runtime ok")
PY
```

The Fullhouse engine is expected at `fullhouse-engine/`. If it is missing:

```bash
git clone https://github.com/uzlez/fullhouse-engine.git
```

Before strategy work, refresh the engine README and check for drift:

```bash
curl -s https://raw.githubusercontent.com/uzlez/fullhouse-engine/main/README.md > /tmp/fullhouse-readme-$(date +%Y%m%d).md
diff /tmp/fullhouse-readme-$(date +%Y%m%d).md fullhouse-engine/README.md || echo "README CHANGED - reconcile before coding"
```

## Build and Validate

Run the bot2 unit suite:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
```

Run sandbox compliance:

```bash
.venv/bin/python tests/test_compliance.py
```

Build the single-file submission:

```bash
.venv/bin/python harness/build_submission.py
```

Smoke-test the generated artifact:

```bash
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

Run a representative 6-max sweep after strategy changes:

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

## Repository Layout

```text
bot2/                       active bot package
  bot.py                    local engine-style loader
  decide.py                 decide(game_state) entrypoint and match state
  context.py                normalized Fullhouse state
  preflop.py                preflop policy
  postflop.py               postflop equity/range policy and caps
  ranges.py                 hand-key utilities and range tables
  equity.py                 eval7 Monte Carlo equity
  opponent/                 stats, profiles, range inference, patterns

harness/
  build_submission.py       builds submission/bot.py
  tournament_runner.py      multi-seed reporting
  match_log.py              logged match driver
  diagnose_losses.py        worst-hand summaries
  bust_audit.py             bust categorization
  high_fidelity_bots/       local-only stronger benchmark opponents
  external_bots/            public-source-inspired adapters
  opp_bots/                 lightweight zoo/adversary bots

tests/
  bot2/                     script-style unit and integration tests
  test_compliance.py        sandbox contract checks

docs/
  BOT_RESULTS.md            current benchmark report
  specs/                    active design spec
  kb/                       strategy and opponent notes
  decisions/                decision log and lessons
```

## High-Fidelity Opponents

`harness/high_fidelity_bots/` contains stronger local benchmark opponents. These
are not part of the submitted bot.

The source-faithful G5 adapter is especially useful for training and evaluation,
but it is local-only: it uses Python.NET, .NET, native libraries, runtime file
I/O, and large G5 model/chart files. Build instructions live in
`harness/high_fidelity_bots/source_faithful/g5/README.md`.

Keep `bot2` submission-clean. Do not import high-fidelity harness code into the
submitted bot.

## Submission Checklist

Before submitting:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
.venv/bin/python tests/test_compliance.py
.venv/bin/python harness/build_submission.py
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/template/bot.py --hands 20 --json
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

Submit `submission/bot.py`, not `bot2/bot.py`.
