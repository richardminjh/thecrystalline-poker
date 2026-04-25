# CLAUDE.md — Poker Solver Project

Operating instructions for any Claude session working in `poker solver/`. Read this first.

## Stay in scope. Always.

**Source of truth:** the engine README at https://github.com/uzlez/fullhouse-engine and the rules listed below. Before writing any code, in any file under `bot/`, ask:

1. Does this comply with every constraint in §"Hard rules from the engine README" below?
2. Does this match a section already approved in `docs/specs/2026-04-25-poker-bot-design.md`?
3. Is this in scope for the current phase per `PROJECT_OVERVIEW.md` §"Build phases"?

If the answer to any of these is **no**, stop. Update the spec or decision log first, then code.

**Re-fetch the engine README at the start of every session.** It may have changed:

```bash
curl -s https://raw.githubusercontent.com/uzlez/fullhouse-engine/main/README.md > /tmp/fullhouse-readme-$(date +%Y%m%d).md
diff /tmp/fullhouse-readme-$(date +%Y%m%d).md fullhouse-engine/README.md || echo "README CHANGED — update CLAUDE.md hard rules"
```

If the README changed since the date below, **stop coding** and reconcile the new rules into this file before continuing.

**Last verified against README:** 2026-04-25 (engine commit unknown — verify on next session).

## Hard rules from the engine README (non-negotiable)

The submitted bot MUST satisfy every one of these. Any code that violates them will get rejected by the sandbox or auto-fold every hand:

1. **Interface is exactly** `def decide(game_state: dict) -> dict`. Function-level. Not a class. Not async.
2. **Action dict** is one of: `{"action": "fold"}` / `{"action": "check"}` / `{"action": "call"}` / `{"action": "raise", "amount": <int>}` / `{"action": "all_in"}`. `amount` is total bet, not raise-by.
3. **2-second wall clock** per `decide()` call. Auto-fold if exceeded. Aim for p99 < 200ms.
4. **256 MB RAM**. **0.5 CPU cores**.
5. **No network calls.** No `requests`, no `urllib`, no sockets.
6. **No file I/O at runtime.** Module load may use `pkgutil.get_data` to read bundled package data — but verify with organisers if in doubt before relying on it. Safer path: embed all data as Python literals or base64-decoded constants in the module.
7. **Allowed libs only:** `eval7`, `numpy`, `scipy`, `treys`. Anything else needs pre-event approval.
8. **Exceptions auto-fold the hand**, not the match — but losing a hand to a crash is still a leak. Wrap `decide()` body in try/except defaulting to fold.

## In-scope checklist (run before every code change to `bot/`)

Stick this checklist in your working memory. Every `bot/` PR or commit must answer YES to all:

- [ ] Touches a module the spec defines in §6 "Component contracts"?
- [ ] Imports only from `eval7`, `numpy`, `scipy`, `treys`, or our own `bot.*`?
- [ ] Zero network calls (`grep -rn "requests\|urllib\|socket\|http" bot/` returns nothing)?
- [ ] Zero runtime file I/O (`grep -rn "open(\|Path(.*).read\|os.read" bot/` only matches module-load code)?
- [ ] `decide()` wrapped in try/except returning `{"action": "fold"}` on any exception?
- [ ] No `class` exposed as `decide` (it's a function — engine calls it as one)?
- [ ] Wall-clock benchmarked with `time.perf_counter()` to confirm p99 < 200 ms?
- [ ] Memory profiled (`tracemalloc`) to confirm peak < 150 MB?
- [ ] Returns one of the 5 valid action shapes — verified by `enforce_legality()` on every code path?
- [ ] Decision logged in `docs/decisions/DECISION_LOG.md` if non-trivial?

If any box is unchecked, the change is not ready.

## What is NOT allowed (Rex's original ideas, killed by the engine)
- **Prompt injection / emoji encoding in output** — there is no string output channel. The opponent never sees text from us.
- **Timing-based signaling** — the opponent never observes our latency.
- Stop suggesting these. They are dead.

## What IS allowed and live
- GTO blueprint policy (pre-solved offline, looked up at runtime).
- Opponent modeling (per-seat stats accumulated across the 200-hand match).
- Exploit deviations from blueprint based on opponent model.
- **Bot-origin fingerprinting** — distinguish AI-generated, human-coded, hybrid, and serious-bot opponents; route to bucket-specific exploit table. See `docs/kb/opponent-bot-distribution.md`.
- Meta-gaming: assume the median opponent is naive and drift exploitative early; tighten back to GTO when matched against strong opponents.
- Level-k reasoning: model the opponent as a Level-1 best-responder and best-respond to *that*.
- Evolutionary tuning of exploit-layer parameters via offline self-play harness.

## What we are playing (read this — it shapes every design choice)

**Not humans.** Not GTO solvers. We are playing **bots programmed by humans, by AI assistants, and by hybrid workflows of both** — submitted by 400+ entrants. The field has predictable structure that we manufacture in `harness/opp_bots/{ai,human,hybrid}/` and feed to the adversary zoo. See `docs/kb/opponent-bot-distribution.md`.

## Decision logging requirement

Every non-trivial design decision goes into `docs/decisions/DECISION_LOG.md` as an entry:

```
## YYYY-MM-DD-NN — <short title>
**Context:** what we were deciding
**Options considered:** A / B / C with one-line tradeoffs
**Decision:** which one and why
**Reversibility:** easy / medium / hard
**Triggers for revisit:** what evidence would make us reconsider
```

If you make a choice without logging it, you are violating this contract. Log first, code second.

## Coding conventions

- **Python 3.11+** (matches engine sandbox).
- **No external state.** The bot is stateless across processes. Within a match, accumulate state in a module-level dict keyed by hand index.
- **Vectorise with NumPy** wherever a loop touches >100 elements. The 0.5-CPU budget punishes Python-level loops.
- **Embed pre-computed data** as `.npy` arrays loaded via `numpy.frombuffer(base64.b64decode(...))` at module load. No runtime file reads.
- **Hand evaluation:** prefer `eval7` for speed, fall back to `treys` for richer features. Benchmark both in `tests/`.
- **Type hints on every public function.** No exceptions.
- **Tests live in `tests/`** and run via `pytest`. Each component has a unit test before it earns the right to be called from `decide()`.

## Workflow conventions

1. **Spec before code.** Anything that touches `bot/decide.py` or its callees needs a section in `docs/specs/2026-04-25-poker-bot-design.md` first.
2. **Plan before execute.** Use TodoWrite/TaskCreate for any 3+ step task.
3. **Verify before claiming done.** Run the engine's `sandbox/match.py` against at least one reference bot before marking a task complete. `node --check`-equivalent (i.e., import-only) is not enough.
4. **Worktrees for parallel branches.** OneDrive breaks multi-branch workflows — use `git worktree add` for any parallel exploration.
5. **Lessons after corrections.** Every time Rex corrects you, append a lesson to `docs/decisions/LESSONS.md` so the next session doesn't repeat it.

## Where to find things

| Need | File |
|---|---|
| Why we chose this architecture | `docs/specs/2026-04-25-poker-bot-design.md` |
| Poker domain knowledge (Rex doesn't know poker — encode it here) | `docs/kb/poker-strategy-kb.md` |
| Every decision and its rationale | `docs/decisions/DECISION_LOG.md` |
| Lessons from mistakes | `docs/decisions/LESSONS.md` |
| The submission entrypoint | `bot/decide.py` |
| The evolutionary loop | `harness/ralph_loop.py` |
| The engine itself (cloned) | `fullhouse-engine/` |

## How to test the bot

```bash
# Single match against a reference bot
python3 fullhouse-engine/sandbox/match.py bot/decide.py fullhouse-engine/bots/shark/bot.py --hands 200

# Round-robin against all reference bots
python3 harness/arena.py --bot bot/decide.py --opponents reference --hands 1000 --seed-pool 32

# Evolutionary loop (long-running)
python3 harness/ralph_loop.py --generations 100 --population 32 --hands-per-match 200
```

## Anti-patterns to avoid

- **Don't add features the spec doesn't demand.** A bug fix doesn't need surrounding cleanup. The bot doesn't need a CLI. The harness doesn't need a web UI.
- **Don't write narrative comments.** Code that needs explaining usually needs rewriting. Reserve comments for the *why* behind a non-obvious choice.
- **Don't trust your own latency claims.** Always run a wall-clock benchmark with `time.perf_counter()` before claiming a function fits the budget.
- **Don't optimise before profiling.** The 2-second budget is generous. Spend it where the profiler tells you to, not where instinct says.
- **Don't skip the decision log.** Future-Claude has no memory; the log is how knowledge transfers across sessions.
