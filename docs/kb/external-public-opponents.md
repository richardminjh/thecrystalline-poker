# External Public Opponents

This note tracks public poker-bot sources used to strengthen bot2 evaluation.
The runnable files under `harness/external_bots/` are original Fullhouse
adapters. They do not vendor third-party source code.

## Runnable Adapter Sources

| Adapter | Fidelity | Source | License | Source commit | Role |
|---|---|---|---|---|---|
| G5-Champion-Style | `archetype` | https://github.com/Nemandza82/g5-poker-bot | MIT | `a2403f558f18f2d1a80effdb4102b3e49bd1e0ff` | ACPC champion-style robust range opponent |
| Slumbot-CFR-Style | `archetype` | https://github.com/ericgjackson/slumbot2019 | MIT | `a74c99dd5e6e2fb50118e3990a25210e9dd0f6b3` | CFR/action-abstraction pressure opponent |
| GTOWizard-MIT-Style | `archetype` | https://github.com/gtowizard-ai/mitpoker-2024 | MIT | `9b7a1dd5440a662da0135a937da4a9c07f7dee57` | MIT/GTO training-house style filtered policy |

## Reference-Only Sources

| Source | License status | Reason |
|---|---|---|
| https://github.com/sebLopezCot/SPAM_pokerbot_2017 | GPL-3.0 | MIT Pokerbots prize winner, but GPL source is not vendored into this repo. |
| https://github.com/whatsdis/pluribus | Not verified | Interesting Pluribus-inspired 6-max reference; keep out of runnable code until license is clear. |
| https://github.com/fabianruiz3/pokerbots-2026 | Not verified | Toss'em Hold'em variant and license unclear; useful for CFR/opponent-profiling ideas only. |

## Evaluation Commands

Smoke-test each adapter:

```bash
.venv/bin/python fullhouse-engine/sandbox/match.py \
  harness/external_bots/champions/g5_champion_style.py \
  fullhouse-engine/bots/template/bot.py --hands 20 --json

.venv/bin/python fullhouse-engine/sandbox/match.py \
  harness/external_bots/champions/slumbot_cfr_style.py \
  fullhouse-engine/bots/template/bot.py --hands 20 --json

.venv/bin/python fullhouse-engine/sandbox/match.py \
  harness/external_bots/champions/gtowizard_mit_style.py \
  fullhouse-engine/bots/template/bot.py --hands 20 --json
```

Champion-pool sweep:

```bash
.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  fullhouse-engine/bots/shark/bot.py \
  harness/external_bots/champions/g5_champion_style.py \
  harness/external_bots/champions/slumbot_cfr_style.py \
  harness/external_bots/champions/gtowizard_mit_style.py \
  harness/opp_bots/sota/bot_pluribus_lite.py \
  --seeds 100 --hands 200 --label "External champion pool"
```
