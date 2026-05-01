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
| G5-Source-Faithful | `source-faithful` | Runs G5's public C# `G5Gym` decision layer, native C++ decision library, opponent-model data, and preflop charts from a local staged runtime. Not submission-compatible. |
| G5-Partial-Port | `partial-port` | Range-robust equity and conservative risk control inspired by G5; not source-faithful. |
| Slumbot-Partial-Port | `partial-port` | CFR-style action abstraction and mixed bucket strategy; no original checkpoints. |
| Abstract-CFR-Blueprint | `solver-blueprint` | Embedded abstract strategy table for Fullhouse-compatible runtime. |

## Source-Faithful G5

Build the external runtime outside the repo:

```bash
.venv/bin/python -m pip install pythonnet
brew install tbb dotnet
.venv/bin/python harness/high_fidelity_bots/source_faithful/g5/build_g5_runtime.py
```

Run a local-only smoke match:

```bash
DOTNET_ROOT=/opt/homebrew/opt/dotnet/libexec \
DYLD_LIBRARY_PATH=/tmp/poker-src-faithful/g5-runtime:/opt/homebrew/lib \
G5_RUNTIME_DIR=/tmp/poker-src-faithful/g5-runtime \
.venv/bin/python fullhouse-engine/sandbox/match.py \
  bot2/bot.py \
  harness/high_fidelity_bots/source_faithful/g5/bot.py \
  --hands 20 --json
```

This is not a hackathon submission target. It uses Python.NET, .NET, native
libraries, runtime file I/O, and large redist data files. `bot2` remains
independent and submission-clean.

## Benchmark Commands

```bash
.venv/bin/python harness/tournament_runner.py \
  bot2/bot.py \
  harness/high_fidelity_bots/source_faithful/g5/bot.py \
  --seeds 100 --hands 200 --label "HF HU G5 source-faithful"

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
  harness/high_fidelity_bots/source_faithful/g5/bot.py \
  harness/high_fidelity_bots/partial_ports/slumbot_partial_port.py \
  harness/high_fidelity_bots/solver_blueprint/abstract_cfr_blueprint.py \
  harness/opp_bots/sota/bot_pluribus_lite.py \
  --seeds 100 --hands 200 --label "High-fidelity mixed pool"
```

## Interpretation

Be precise in result summaries:

- Passing these benchmarks means bot2 beat repo-local high-fidelity opponents.
- Partial-port and solver-blueprint rows do not mean bot2 beat actual G5,
  Slumbot, or full-game GTO.
- A result may be called champion-equivalent only after the bot is marked
  `source-faithful` or its deviations are small and measured.
