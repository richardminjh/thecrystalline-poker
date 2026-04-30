# High-Fidelity Opponents

The lightweight zoo is useful for exploit probes, but it should not be
described as actual champion-bot validation. High-fidelity benchmarks live in
`harness/high_fidelity_bots/` and carry explicit fidelity labels.

## Fidelity Labels

| Label | Meaning |
|---|---|
| `archetype` | Original hand-written behavioral approximation. |
| `partial-port` | Public strategy ideas are ported, but original source/runtime is not running. |
| `source-faithful` | Original permissively licensed code runs behind a thin Fullhouse adapter. |
| `solver-blueprint` | Compact abstracted strategy table used at runtime; not full GTO unless documented. |

Current high-fidelity bots:

| Bot | Tier | Notes |
|---|---|---|
| G5-Partial-Port | `partial-port` | Range-robust equity and conservative risk control inspired by G5; not source-faithful. |
| Slumbot-Partial-Port | `partial-port` | CFR-style action abstraction and mixed bucket strategy; no original checkpoints. |
| Abstract-CFR-Blueprint | `solver-blueprint` | Embedded abstract strategy table for Fullhouse-compatible runtime. |

## Benchmark Commands

```bash
.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  harness/high_fidelity_bots/partial_ports/g5_partial_port.py \
  --seeds 100 --hands 200 --label "HF HU G5 partial-port"

.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  harness/high_fidelity_bots/partial_ports/slumbot_partial_port.py \
  --seeds 100 --hands 200 --label "HF HU Slumbot partial-port"

.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  harness/high_fidelity_bots/solver_blueprint/abstract_cfr_blueprint.py \
  --seeds 100 --hands 200 --label "HF HU abstract CFR blueprint"

.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  fullhouse-engine/bots/shark/bot.py \
  harness/high_fidelity_bots/partial_ports/g5_partial_port.py \
  harness/high_fidelity_bots/partial_ports/slumbot_partial_port.py \
  harness/high_fidelity_bots/solver_blueprint/abstract_cfr_blueprint.py \
  harness/opp_bots/sota/bot_pluribus_lite.py \
  --seeds 100 --hands 200 --label "High-fidelity mixed pool"
```

## Interpretation

Be precise in result summaries:

- Passing these benchmarks means bot2 beat repo-local high-fidelity opponents.
- It does not mean bot2 beat actual G5, Slumbot, or full-game GTO.
- A result may be called champion-equivalent only after the bot is marked
  `source-faithful` or its deviations are small and measured.

