# Opponent Bot Distribution

The hackathon field is not a normal poker table. We are playing bots written by
humans, by AI assistants, and by hybrid workflows. The adversary zoo in
`harness/opp_bots/` exists to keep bot2 from overfitting only to the four engine
reference bots.

## Buckets

- **Reference bots:** the engine's template, aggressor, mathematician, shark,
  and ref_bot_2.
- **Human-coded naive:** simple rules, pot-odds mistakes, overcalling,
  overvaluing top pair, and incomplete position handling.
- **AI-generated naive:** clean-looking but mechanical policy, weak range
  reasoning, predictable c-bets, and poor multi-street discipline.
- **Hybrid:** AI scaffold with one or two human patches. Often fixes the most
  obvious leak while leaving structural mistakes.
- **Serious bots:** tighter preflop, range-aware postflop, and explicit
  anti-maniac guards.

## Current Zoo

The repo keeps representative adversaries under:

- `harness/opp_bots/human/`
- `harness/opp_bots/ai/`
- `harness/opp_bots/hybrid/`
- `harness/opp_bots/community/`
- `harness/opp_bots/sota/`

These are test opponents, not submission candidates. They should remain
self-contained so harnesses can load them without importing bot2.

## How Bot2 Uses This

`bot2/opponent/stats.py` tracks raw events across hands. `bot2/opponent/profile.py`
turns those counts into Bayesian-smoothed frequencies. `bot2/opponent/patterns.py`
detects concrete signatures such as:

- always c-bets
- multi-street barreler
- only premium 3-bets
- loose 3-bettor
- calling station
- folds to aggression
- passive postflop

`bot2/opponent/exploit.py` maps those patterns into deviation hints. The mapping
exists, but policy wiring is still intentionally listed as open work in the v2
spec until it is integrated and tested.

## Testing Guidance

Do not judge strategy changes from one seed or one opponent. Use at least:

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

For larger changes, add adversary-zoo bots and inspect bust hands with
`harness/bust_audit.py`.
