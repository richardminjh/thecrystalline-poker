# TheCrystalline Poker Bot

TheCrystalline is a six-max No-Limit Texas Hold'em bot built for the
Fullhouse Hackathon 2026 engine. It is designed as a practical tournament bot:
range-disciplined preflop, equity-driven postflop, opponent-aware inside a
match, and deliberately conservative in high-pressure turn and river spots.

The active implementation is the Python package in `bot2/`. The hackathon
portal expects a single `bot.py`, so `harness/build_submission.py` flattens the
package into `submission/bot.py` when needed.

## What Makes It Different

TheCrystalline is not a full solver. It is a fast heuristic poker agent with
three goals:

- Take profitable preflop aggression with a position-aware range model.
- Keep extracting value with real made hands and strong equity.
- Avoid tournament-ending stack-offs with marginal showdown hands when a strong
  field applies credible large pressure.

That last point came from tournament hand-history review. Earlier versions won
large pots but paid off too often with hands like weak top pair, second pair,
board-assisted two pair, and exposed straights/trips on dangerous boards. The
final bot keeps the high-upside value engine while adding a narrow finals risk
layer that folds or calls only in those specific pressure patterns.

## How The Bot Works

### 1. Engine entrypoint

Fullhouse calls:

```python
def decide(game_state: dict) -> dict:
    ...
```

`bot2/decide.py` wraps the whole pipeline in a failure-safe `try/except`,
updates per-match opponent statistics, builds a normalized `HandContext`, then
dispatches to preflop or postflop policy.

The only legal return shapes are:

```python
{"action": "fold"}
{"action": "check"}
{"action": "call"}
{"action": "raise", "amount": 1200}  # total bet amount
{"action": "all_in"}
```

If policy ever asks to check while facing a bet, the final converter folds
rather than silently calling. That guard prevents a safety decision from
becoming an accidental call-off.

### 2. Context normalization

`bot2/context.py` turns the raw engine state into a `HandContext` with:

- street, hole cards, board, pot, amount owed, stack, and position;
- tagged action history by street;
- effective stack and SPR;
- active opponents and primary aggressor;
- preflop pressure flags such as facing a 3-bet or 4-bet.

The rest of the bot reads this normalized context instead of reaching directly
into the raw engine dictionary.

### 3. Preflop policy

`bot2/preflop.py` uses canonical hand keys from `bot2/ranges.py`:

- unopened pots use position and stack-depth open ranges;
- facing an open uses 3-bet and flat-call ranges;
- facing 3-bets and 4-bets uses tighter defense ranges;
- short stacks use push-fold ranges;
- early and oversized stack-off spots are capped unless the hand is genuinely
  premium.

Some range boundaries are frequency-mixed, so hands near the edge are not
played identically every time.

### 4. Postflop baseline

`bot2/postflop.py` first estimates villain range from preflop action and
opponent profile. It then runs bounded Monte Carlo equity with `eval7`:

- flop: 150 iterations;
- turn: 120 iterations;
- river: 80 iterations.

The baseline policy combines equity, pot odds, board texture, SPR, position,
and whether the bot is facing a bet. It value-bets strong hands, c-bets and
semi-bluffs selectively, calls when price and realization are good enough, and
folds weak hands to poor prices.

Multiway pots use a conservative equity discount rather than expensive full
multiway enumeration. This was tested because it is theoretically cleaner, but
the simpler discount was more stable for the submitted bot.

### 5. Opponent modeling

`bot2/opponent/` tracks in-match behavior:

- VPIP, PFR, 3-bet, 4-bet, c-bet, fold-to-c-bet, barrel, and aggression counts;
- Bayesian-smoothed profiles so tiny samples do not overreact;
- pattern detectors for loose 3-bettors, calling stations, passive players,
  frequent folders, and multi-street barrelers.

Postflop policy uses these deviations carefully. The bot value-bets thinner
against stations, bluffs more against folders, and respects sudden aggression
from passive opponents.

### 6. Finals risk layer

The final submission adds a narrow pressure-aware cap after the baseline
postflop decision. It only affects high-risk spots and preserves value with
real made hands.

It can cap:

- weak or medium top pair facing large turn/river pressure;
- top pair top kicker only under extreme repeated pressure on paired or highly
  connected boards;
- second pair, weak pair, board pair only, and underpairs facing large river
  barrels;
- board-assisted two pair, such as pocket pair plus paired board;
- non-set trips on super-connected boards;
- straights, trips, two pair, and one-pair hands on four-flush boards when the
  bot does not hold a flush or full house;
- multiway terminal calls with one-pair hands;
- marginal hands after turn raise wars.

It explicitly does not cap:

- full house or better;
- real flushes;
- clean sets except on four-flush danger boards;
- clean strong value on dry boards;
- premium preflop all-ins;
- ordinary checked-to value betting when there is no credible pressure.

The goal is not passivity. The goal is to keep betting and raising value while
stopping avoidable tournament-ending calls and jams.

## Repository Layout

```text
bot2/                       active bot package
  bot.py                    local engine-style loader
  decide.py                 engine entrypoint and action conversion
  context.py                normalized Fullhouse game state
  preflop.py                preflop range policy
  postflop.py               postflop equity policy and risk caps
  ranges.py                 hand keys, ranges, and stack-depth tables
  equity.py                 eval7 Monte Carlo equity
  opponent/                 stats, profiles, range inference, patterns

harness/
  build_submission.py       builds the single-file submission artifact
  tournament_runner.py      multi-seed local tournament sweeps
  match_log.py              logged match driver
  diagnose_losses.py        worst-hand summaries
  bust_audit.py             bust categorization
  high_fidelity_bots/       stronger local benchmark opponents
  external_bots/            public-source-inspired adapters
  opp_bots/                 lightweight zoo/adversary bots

tests/
  bot2/                     script-style unit and integration tests
  test_compliance.py        sandbox contract checks

docs/
  BOT_RESULTS.md            validation and benchmark snapshot
  specs/                    architecture notes
  kb/                       strategy and opponent notes
  decisions/                design decisions and lessons
```

## Setup

Create a virtual environment and install the runtime dependencies:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
```

The Fullhouse engine is a separate upstream repository and is intentionally not
tracked here. Clone it next to the bot when you want sandbox matches:

```bash
git clone https://github.com/uzlez/fullhouse-engine.git
```

Expected local layout:

```text
thecrystalline-poker/
fullhouse-engine/
```

If your engine clone lives inside this repo while developing, `.gitignore`
keeps it out of commits.

## Build

Build the single-file submission artifact:

```bash
.venv/bin/python harness/build_submission.py
```

This writes `submission/bot.py`. The generated file is ignored by git because
`bot2/` is the source of truth.

## Validate

Run all bot tests:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
```

Run sandbox compliance:

```bash
.venv/bin/python tests/test_compliance.py
```

Smoke-test the generated artifact against the Fullhouse sandbox:

```bash
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

Run a representative six-max sweep after strategy changes:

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

## Submission Checklist

Before uploading a tournament bot:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
.venv/bin/python tests/test_compliance.py
.venv/bin/python harness/build_submission.py
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/template/bot.py --hands 20 --json
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

Upload `submission/bot.py`, not `bot2/bot.py`.

## Notes

- This repository contains the bot and local evaluation harnesses, not the
  Fullhouse engine itself.
- The benchmark opponents are for local regression testing. They are not part
  of the submitted bot.
- No runtime network calls or file I/O are allowed in the submission artifact.
- The strategy is intentionally transparent and test-heavy rather than solver
  perfect. The main engineering objective is reliable positive EV under the
  Fullhouse interface and time limits.
