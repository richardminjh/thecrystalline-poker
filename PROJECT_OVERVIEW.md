# Project Overview — Fullhouse Hackathon Poker Bot

## One-line goal
Win the Fullhouse Hackathon 2026 (Quadrature Capital, Jun 1–5) by submitting a 6-max No-Limit Texas Hold'em bot that places top-32 in the Swiss qualifier and wins the live-streamed bracket.

## Why this project exists
- £4000+ prize pool, £500 first place, plus office tours and intros at top quant firms.
- 400+ entrants, top 32 advance. Skill ceiling is real — every Annual Computer Poker Competition winner since inception has used CFR-derived methods.
- Rex has no prior poker domain knowledge. The bot must encode that knowledge for him.

## What we are building
A Python bot that exposes a single function:

```python
def decide(game_state: dict) -> dict
```

…wrapped around a three-layer architecture:

1. **Blueprint policy (GTO floor)** — pre-solved 6-max NLHE strategy compressed into an embedded lookup. Plays approximately game-theory-optimal against unknown opponents.
2. **Opponent model + exploit layer** — tracks per-seat statistics across the 200-hand match (VPIP, PFR, 3-bet%, fold-to-cbet, WTSD, aggression factor) and, once samples accrue, deviates the blueprint toward the maximum-EV exploit.
3. **Evolutionary tuning harness (offline)** — agent swarm runs continuous self-play tournaments with mutated parameters, archives Pareto-frontier bots, and selects champions for submission.

## What we are explicitly NOT building
- **Prompt-injection / emoji exploits** — the engine has no chat channel. Bots return action dicts only. Dead surface.
- **Timing-based covert channels** — the opponent never observes our `decide()` latency. Dead surface.
- **Full real-time CFR search** — 0.5 CPU + 2s budget is too tight for vanilla solving on every decision. We pre-solve offline and look up at runtime.

## Engine constraints (verified from the README)
| Constraint | Value | Implication |
|---|---|---|
| Interface | `decide(state) -> action_dict` | Function-level, not class. State-passing, not OO. |
| Decision budget | 2 seconds | Lookups + bounded heuristics only. No deep search. |
| Memory | 256 MB | Compressed blueprint must fit in ~150 MB headroom. |
| CPU | 0.5 cores | Single-threaded effective. Vectorise with NumPy. |
| Network | Forbidden | No external solver calls. |
| File I/O | Forbidden | All data embedded in module via `pkgutil`-style constants or pickled blobs imported at module load. |
| Allowed libs | `eval7`, `numpy`, `scipy`, `treys` | Hand evaluation via `eval7`/`treys`. Linear algebra via `numpy`. |
| Format | 6-max NLHE | Blueprint must cover all 6 positions. |
| Tournament | Swiss (3×200 hands) → top 32 → bracket | EV per hand is the metric. |

## Project structure (target)
```
poker solver/
├── PROJECT_OVERVIEW.md          # this file
├── CLAUDE.md                    # operating instructions for future Claude sessions
├── docs/
│   ├── specs/
│   │   └── 2026-04-25-poker-bot-design.md   # the architectural spec
│   ├── kb/
│   │   └── poker-strategy-kb.md             # strategy knowledge graph
│   └── decisions/
│       └── DECISION_LOG.md                  # every non-trivial choice + rationale
├── bot/                         # submission code (single Python module)
│   ├── __init__.py
│   ├── decide.py                # entrypoint exposing decide()
│   ├── blueprint/               # compressed pre-solved policy
│   ├── opponent/                # opponent model + exploit layer
│   └── eval/                    # hand-evaluation helpers
├── training/                    # offline (NOT submitted)
│   ├── solver/                  # CFR / blueprint generation
│   ├── abstraction/             # bucketing (k-means + EMD)
│   └── datasets/                # IRC + PHH hand histories
├── harness/                     # evolutionary tuning loop
│   ├── ralph_loop.py            # the self-running mutation/eval/archive cycle
│   ├── arena.py                 # round-robin tournament runner
│   ├── mutation.py              # parameter mutation operators
│   └── archive/                 # Pareto-frontier bot snapshots
├── fullhouse-engine/            # cloned from github.com/uzlez/fullhouse-engine
└── tests/                       # unit tests for bot components
```

## Build phases
1. **Phase 0 — Setup.** Clone engine, scaffold project, write spec + KB + decision log. (This phase.)
2. **Phase 1 — Blueprint.** Source pre-solved 6-max preflop ranges (RangeConverter / GTO Wizard exports). Build postflop heuristic policy informed by Pluribus paper. Compress and embed.
3. **Phase 2 — Opponent model.** Implement per-seat stats tracking + exploit deviation rules. Tune against the four reference bots.
4. **Phase 3 — Harness.** Build round-robin arena. Add mutation operators over exploit-layer parameters. Run continuous self-play.
5. **Phase 4 — Ralph Loop.** Wire the harness as a self-running evolutionary loop with archiving and selection.
6. **Phase 5 — Hardening.** Sandbox compliance, time-budget enforcement, memory profiling, crash safety.
7. **Phase 6 — Submission.** Final regression run against reference bots and Pareto-frontier internal champions. Submit.

## Success metrics
| Metric | Target |
|---|---|
| Win rate vs `bots/template/bot.py` | >75% over 1000 hands |
| Win rate vs `bots/aggressor/bot.py` | >85% (exploit pure aggression) |
| Win rate vs `bots/mathematician/bot.py` | >70% (exploit calling station) |
| Win rate vs `bots/shark/bot.py` | >55% (this is the realistic test) |
| Win rate vs internal champion (post-Phase 4) | >50% (proves we keep improving) |
| Decision latency p99 | <200 ms (10× margin under 2s) |
| Memory at peak | <150 MB (40% margin under 256 MB) |
| Crash rate | 0% across 10k hands |

## References we lean on
- [Fullhouse engine repo](https://github.com/uzlez/fullhouse-engine)
- [Pluribus paper (Brown & Sandholm, 2019)](https://www.science.org/doi/10.1126/science.aay2400)
- [Pluribus reimplementations on GitHub](https://github.com/topics/pluribus)
- [DecisionHoldem (open-source HUNL CFR)](https://github.com/AI-Decision/DecisionHoldem)
- [Potential-Aware EMD abstraction (Sandholm)](https://www.cs.cmu.edu/~sandholm/potential-aware_imperfect-recall.aaai14.pdf)
- [PHH dataset (~21M NLHE hands)](https://zenodo.org/records/13997158)
- [IRC Poker Database (~10M hands)](http://poker.cs.ualberta.ca/irc_poker_database.html)
- [Free GTO 6-max preflop charts](https://rangeconverter.com/free-poker-charts)
- [Annual Computer Poker Competition history](http://www.computerpokercompetition.org/)
