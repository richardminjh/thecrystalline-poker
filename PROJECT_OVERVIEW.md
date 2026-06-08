# TheCrystalline Project Overview

## Goal

TheCrystalline is a six-max No-Limit Texas Hold'em bot for the Fullhouse
Hackathon 2026 engine. The source of truth is `bot2/`; the upload artifact is a
generated single-file `submission/bot.py`.

The bot is built to play a profitable tournament style: apply pressure with
well-structured ranges and strong value, but avoid voluntary stack-offs with
marginal hands when opponents show credible turn or river strength.

## Active Surface

Core bot work should stay in:

- `bot2/`
- `tests/bot2/`
- `tests/test_compliance.py`
- `harness/` tools that test, package, or benchmark `bot2`
- `docs/` strategy, architecture, and result notes

Generated files such as `submission/bot.py`, archive JSONs, local engine clones,
virtualenvs, and `__pycache__` directories are not source artifacts.

## Engine Contract

The engine imports one function:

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

The submitted bot must stay under the engine runtime limit, avoid network
calls, avoid runtime file I/O, and catch failures by returning a valid action.

## Architecture

1. `bot2/decide.py` owns the engine entrypoint, per-match opponent state,
   dispatch by street, and conversion from internal `Decision` objects to legal
   action dictionaries.
2. `bot2/context.py` normalizes raw Fullhouse state into `HandContext`.
3. `bot2/preflop.py` uses position and stack-depth ranges from
   `bot2/ranges.py`, with short-stack push-fold and tight stack-off guards.
4. `bot2/postflop.py` estimates equity with `bot2/equity.py`, infers villain
   ranges through `bot2/opponent/range_inference.py`, applies opponent-profile
   deviations, and then applies commitment/risk caps.
5. `bot2/opponent/` tracks raw stats, Bayesian profiles, behavioral patterns,
   and exploit hints.
6. `bot2/safety.py` is the last-resort fallback for malformed states or
   unexpected exceptions.

## Final Strategy Shape

- Preflop: position-aware opens, selective 3-bets, tight oversized 3-bet/4-bet
  defense, and short-stack push-fold.
- Postflop baseline: bounded Monte Carlo equity versus inferred range, pot-odds
  calls, value betting by equity bucket, selective bluffing, and basic multiway
  discounting.
- Opponent adaptation: Bayesian-smoothed in-match stats drive small deviations
  against folders, stations, loose 3-bettors, passive players, and barrelers.
- Finals risk layer: turn/river-only caps for marginal pairs, board-assisted
  two pair, exposed straights/trips, and one-pair hands facing large or
  repeated pressure.
- Safety: generated submission file, no runtime file I/O, no network calls,
  exception-safe `decide()`, and direct compliance tests.

## Validation

Before claiming a strategy change is ready:

```bash
for f in tests/bot2/test_*.py; do .venv/bin/python "$f" || exit 1; done
.venv/bin/python tests/test_compliance.py
.venv/bin/python harness/build_submission.py
.venv/bin/python fullhouse-engine/sandbox/match.py \
  submission/bot.py fullhouse-engine/bots/shark/bot.py --hands 20 --json
```

For strategy changes, also run multi-seed six-max sweeps and review changed
large-loss/large-win hands before shipping.
