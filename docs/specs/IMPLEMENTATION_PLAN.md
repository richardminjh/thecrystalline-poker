# Implementation Plan — Autonomous Build

**Status:** Active execution
**Author:** Claude (autonomous mode)
**Goal:** ship a working bot + running Ralph Loop before Rex wakes up.

## Sequence (executed in order, each phase gated on the prior)

| # | Phase | Output | Validation | Subagent? |
|---|---|---|---|---|
| 1 | Engine clone + sanity | `fullhouse-engine/` cloned, `python sandbox/match.py template aggressor --hands 50` runs | Match completes without error | No |
| 2 | Bot skeleton | `bot/decide.py` returns valid action for any state | `python sandbox/match.py bot/decide.py template --hands 20` no crash | No |
| 3 | Eval primitives | `bot/eval/equity.py` (Monte-Carlo via eval7) | unit test: AKs vs random ≈ 67% | No |
| 4 | Heuristic baseline | `bot/decide.py` v1 — pot-odds + equity + position | beats template ≥60% over 200 hands | No |
| 5 | Preflop blueprint | `bot/blueprint/preflop.py` (6-max GTO ranges, hand-coded) | beats shark ≥50% | No |
| 6 | Postflop logic | `bot/blueprint/postflop.py` (texture/SPR/equity-driven) | no regression vs phase 4 | No |
| 7 | Opponent model | `bot/opponent/{stats,classifier,fingerprint,exploit}.py` | beats phase-6 self ≥52% over 1000 hands | No |
| 8 | Adversary zoo | 12+ bots in `harness/opp_bots/{ref,human,ai,hybrid}/` | each bot loads + plays one match | Yes — parallel writers |
| 9 | Arena | `harness/arena.py` round-robin + fitness vector | runs 8×8 round robin under 10 min | No |
| 10 | Ralph Loop | `harness/ralph_loop.py` Observe→Test→Improve + Pareto archive | runs 1 generation end-to-end | No |
| 11 | Hardening | timing guards, memory profile, exception safety | p99 < 200ms over 5000 hands | No |
| 12 | Launch | run loop in background, dashboard writes to `docs/decisions/PROGRESS.md` | progress visible | No |

## Subagent strategy

- **Adversary zoo writers** — spawn 4 parallel subagents (`general-purpose`), each writes 3 distinct bots (preflop-only, calling-station, maniac, GTO-purist, human-buggy variants). Each subagent gets a tight spec sheet and writes Python files only.
- **Code review** — after every major phase, dispatch a `code-reviewer` subagent with the diff to catch sandbox violations (network calls, file I/O, slow paths) and exception-safety leaks.
- **All other phases run in main thread** to keep architectural coherence.

## Risk register & contingencies

| If this happens | Then |
|---|---|
| `eval7` fails to install on Windows | Fall back to `treys` for everything; mark `eval7` as Linux-deploy-only. |
| `fullhouse-engine` clone fails | Build a minimal stand-in engine sufficient to run round-robin. Document in decision log. |
| OpenRouter not configured | Generate AI-archetype bots via prompt-templated stubs in code; document mismatch. |
| Phase 4 bot regresses below baseline | Revert to phase-3 snapshot, narrow the change, re-test. |
| Ralph Loop won't converge | Run anyway — generation snapshots are the artifact even without convergence. |

## Progress recording

Every completed phase appends to `docs/decisions/PROGRESS.md` with timestamp, what shipped, validation result, and any deviations from this plan. Rex reads this when he wakes up.
