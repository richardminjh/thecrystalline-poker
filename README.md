# Poker Solver — Fullhouse Hackathon 2026

Submission bot + evolutionary harness for the Fullhouse Hackathon (Quadrature Capital, June 2026). 6-max No-Limit Texas Hold'em.

## Quick start

```bash
# 1. Clone the engine (if you haven't)
git clone https://github.com/uzlez/fullhouse-engine.git

# 2. Run a single match: our bot vs the reference shark, 200 hands
python harness/arena.py bot/bot.py fullhouse-engine/bots/shark/bot.py --hands 200

# 3. Round-robin against all reference bots + our adversary zoo
python harness/arena.py bot/bot.py \
    fullhouse-engine/bots/template/bot.py \
    fullhouse-engine/bots/aggressor/bot.py \
    fullhouse-engine/bots/mathematician/bot.py \
    fullhouse-engine/bots/shark/bot.py \
    --hands 200

# 4. Compliance + smoke tests (sandbox-safe checks)
python tests/test_compliance.py

# 5. Run the Ralph Loop (mutate -> evaluate -> archive, indefinitely)
python harness/ralph_loop.py --population 6 --hands 100 --seeds 2 --max-time-h 8
# Watch: tail -f harness/archive_log.txt
# Champion bot lands at: harness/archive/champion/bot.py
```

## Architecture

```
bot/                          # the submission (single Python module)
  decide.py                   # def decide(game_state) -> dict (the entrypoint)
  bot.py                      # thin wrapper used by spec_from_file_location loaders
  params.py                   # tunable parameters — the evolution surface
  blueprint/preflop.py        # 6-max GTO-style preflop ranges, position-aware
  blueprint/postflop.py       # equity + texture + SPR-driven postflop policy
  opponent/stats.py           # per-seat counters (VPIP/PFR/3B/AF/WTSD/cbet)
  opponent/tracker.py         # action-log replay + archetype + fingerprint
  opponent/exploit.py         # archetype × origin -> deviation multipliers
  eval/equity.py              # Monte Carlo equity via eval7 (treys-backed shim)

harness/                      # offline (NOT submitted)
  arena.py                    # in-process match runner (bypasses Windows sandbox bug)
  mutation.py                 # parameter mutation, crossover, materialisation
  ralph_loop.py               # Observe -> Test -> Improve evolutionary loop
  opp_bots/                   # 14 adversary bots (human/ai/hybrid archetypes)
  archive/                    # generation snapshots + champion + log

docs/
  PROJECT_OVERVIEW.md
  CLAUDE.md                   # operating rules for future Claude sessions
  specs/
    2026-04-25-poker-bot-design.md      # architectural spec
    ralph-loop-design.md                 # Observe -> Test -> Improve
    IMPLEMENTATION_PLAN.md
  kb/
    poker-strategy-kb.md                 # Zettelkasten domain KB
    opponent-bot-distribution.md         # field meta-strategy (AI+human+hybrid)
  decisions/
    DECISION_LOG.md                      # every architecture choice
    PROGRESS.md                          # autonomous build journal
    LESSONS.md
```

## Engine compatibility shim

Engine and reference bots depend on `eval7`. `eval7 0.1.7` does not have a prebuilt wheel for Windows / Python 3.13 (needs MSVC build tools). We installed a `treys`-backed `eval7` shim at `~/AppData/Roaming/Python/Python313/site-packages/eval7/__init__.py` exposing the same `Card / evaluate / handtype` API. The hackathon sandbox uses Linux Docker where the real `eval7` binary works — our bot's allow-list is the same either way.

## Running on Linux (the actual sandbox)

The real submission runs in the engine's Docker sandbox under Linux. There:
- Real `eval7` is available — the shim is irrelevant.
- The engine runs each bot in an isolated process with 256 MB RAM, 0.5 CPU, no network, no file I/O.
- We use `signal.SIGALRM` for the 2 s timeout (which works on Linux but not Windows — hence our in-process arena for local development).
