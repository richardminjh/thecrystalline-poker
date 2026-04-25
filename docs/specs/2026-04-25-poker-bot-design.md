# Spec — Fullhouse Hackathon Poker Bot

**Status:** Draft v1 · awaiting Rex review
**Date:** 2026-04-25
**Owner:** Rex (rexheng@gmail.com)
**Author:** Claude (autonomous, per Rex's "you decide" mandate)

---

## 1. Goal

Win the Fullhouse Hackathon 2026 (Quadrature Capital, June 1–5).

**Concrete success criterion:** finish top-32 in the Swiss qualifier (3 × 200 hands), then win the live-streamed bracket of 32 on Day 3.

The bot is a single Python module exposing `def decide(game_state: dict) -> dict`. Everything else — solver runs, hand-history mining, evolutionary tuning — is offline infrastructure, not part of the submission.

**Critical framing:** we are NOT playing humans, GTO solvers, or the four reference bots. We are playing **bots programmed by humans, by AI assistants, and by hybrid workflows of both**. The median entrant submits either a hand-coded heuristic or LLM-generated code (or a mix), with a thinner top-tail of serious researchers. That joint distribution is predictable, reproducible (manufacture human-style bots via prompt-as-CS-student + AI-style bots via OpenRouter), and exploitable with separate fingerprints per bucket. See [docs/kb/opponent-bot-distribution.md](../kb/opponent-bot-distribution.md) for the full meta-strategy.

## 2. Non-goals (explicitly killed)

| Killed idea | Why |
|---|---|
| Emoji prompt injection in output | Engine has no chat channel. `decide()` returns an action dict only. |
| Latency-based covert signaling | Opponents do not observe our `decide()` wall-clock. |
| Real-time CFR search at decision time | 0.5 CPU + 2s budget can't run vanilla NLHE search. Re-evaluate post-Phase 4 if profiling allows. |
| Online learning during a match | Sandbox forbids file I/O and network — no persistent state across processes. In-match opponent stats persist via module-globals, no further. |
| LLM at runtime | Network forbidden, model weights blow the 256 MB budget. LLMs are useful offline (synthesising training opponents) but not at inference. |

## 3. Engine contract (verified from README)

```python
# bot/decide.py
def decide(game_state: dict) -> dict:
    ...
```

`game_state` keys, all read-only:

| Key | Type | Meaning |
|---|---|---|
| `your_cards` | `list[str]` | Two hole cards, e.g. `["As", "Kh"]` (rank + suit, lowercased suits). |
| `community_cards` | `list[str]` | 0/3/4/5 cards depending on street. |
| `street` | `str` | `"preflop"` / `"flop"` / `"turn"` / `"river"`. |
| `pot` | `int` | Total chips in pot before our action. |
| `your_stack` | `int` | Our remaining chips. |
| `amount_owed` | `int` | Chips we must put in to call. |
| `can_check` | `bool` | True iff `amount_owed == 0`. |
| `current_bet` | `int` | Highest bet this street. |
| `min_raise_to` | `int` | Minimum legal total raise. |
| `players` | `list[dict]` | Public per-seat info (stack, position, last action). |
| `action_log` | `list` | Every action this hand in chronological order. |

Valid return values:
- `{"action": "fold"}`
- `{"action": "check"}` (only when `can_check`)
- `{"action": "call"}`
- `{"action": "raise", "amount": <int total bet>}` (must satisfy `amount >= min_raise_to`)
- `{"action": "all_in"}`

Invalid returns auto-fold the hand. Exceptions auto-fold the hand. Timeouts auto-fold the hand. The match continues regardless.

**Sandbox limits:** 2 s wall clock, 256 MB RAM, 0.5 CPU core, no network, no runtime file I/O. Allowed libs: `eval7`, `numpy`, `scipy`, `treys`.

## 4. Architecture

Three layers. Bottom layer is loaded once at module import; middle layer mutates per-match in module globals; top layer runs every decision.

```
┌──────────────────────────────────────────────────────────────┐
│ decide(game_state)                                           │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Layer 3 — Decision Engine                                │ │
│ │  · feature extraction (hand bucket, board texture, SPR)  │ │
│ │  · blueprint lookup → policy distribution                │ │
│ │  · exploit deviation (driven by opponent model)          │ │
│ │  · safety net (legal-action enforcement, time guard)     │ │
│ └────────────────┬─────────────────────────────────────────┘ │
│                  │                                            │
│ ┌────────────────┴─────────────────────────────────────────┐ │
│ │ Layer 2 — Opponent Model (per-match, in-memory)          │ │
│ │  · per-seat counters: VPIP, PFR, 3B%, fold-to-cbet, AF   │ │
│ │  · archetype classifier: nit / TAG / LAG / fish / maniac │ │
│ │  · exploit deltas: how much to deviate from blueprint    │ │
│ └──────────────────────────────────────────────────────────┘ │
│                                                              │
│ ┌──────────────────────────────────────────────────────────┐ │
│ │ Layer 1 — Blueprint Policy (compiled in, read-only)      │ │
│ │  · preflop ranges: 6 positions × action history          │ │
│ │  · postflop policy: hand bucket × board bucket × action  │ │
│ │  · stored as quantised int8 lookup tables                │ │
│ └──────────────────────────────────────────────────────────┘ │
└──────────────────────────────────────────────────────────────┘
```

### 4.1 Layer 1 — Blueprint policy

**What it is:** a frozen, pre-solved 6-max NLHE policy. Given a feature key (position, hand bucket, action history, board bucket on postflop streets), it returns a probability distribution over `{fold, call, raise_small, raise_big, all_in}`.

**Sourcing strategy** (in order of preference):
1. **Preflop:** scrape and digitise published 6-max GTO ranges from RangeConverter / GTO Wizard. ~169 starting hands × 6 positions × ~6 facing-action contexts ≈ ~6 KB raw, fits trivially.
2. **Flop:** use Pluribus-style blueprint approximation. Cluster flops into ~200 buckets via k-means on equity-distribution histograms. For each (hand_bucket × flop_bucket × pot_type), store action distribution.
3. **Turn/river:** smaller bucket count (~50 each), mostly heuristic value/bluff frequencies driven by board texture and SPR (stack-to-pot ratio).

**Storage:**
- Quantise probabilities to int8 (256 levels, ~0.4% precision — sufficient for mixed strategies).
- Embed as base64-encoded `bytes` literal in `bot/blueprint/_data.py`. Decode + `numpy.frombuffer` at module load.
- Total budget: <50 MB embedded (post-base64 ~67 MB literal).

**Why not full CFR offline:** training a 6-max NLHE blueprint at Pluribus scale is months of compute. We bootstrap from published ranges and refine with limited self-play CFR on smaller abstractions.

### 4.2 Layer 2 — Opponent model

State lives in `bot.opponent.state` as a module-global dict keyed by seat index. Updated on every observed action via `action_log`. Wiped at process boundary (which is fine — the engine likely fresh-spawns per match).

**Tracked per opponent:**

| Stat | Definition | Use |
|---|---|---|
| `vpip` | % of hands voluntarily put $ in pot preflop | Fish/nit detection |
| `pfr` | % of hands raised preflop | TAG vs passive |
| `three_bet` | % of preflop facing-raise that 3-bets | Aggression |
| `fold_to_3b` | % fold when facing 3-bet | Re-steal viability |
| `cbet_flop` | % of flops c-bet as preflop aggressor | Postflop predictability |
| `fold_to_cbet` | % fold facing c-bet | Float frequency |
| `wtsd` | % went-to-showdown given saw flop | Stickiness |
| `af` | aggression factor: (raises+bets) / calls | Style classifier |
| `hands_observed` | int counter | Confidence weight |

**Archetype classifier:**

```python
def classify(stats):
    n = stats["hands_observed"]
    if n < 12: return "unknown"          # use blueprint, no exploit
    if stats["vpip"] > 0.45 and stats["af"] < 1: return "calling_station"
    if stats["vpip"] > 0.40 and stats["af"] > 2.5: return "maniac"
    if stats["vpip"] < 0.18: return "nit"
    if stats["vpip"] < 0.25 and stats["pfr"] > 0.18: return "TAG"
    if stats["pfr"] > 0.28: return "LAG"
    return "default"
```

**Exploit-deviation table** (lookup by archetype → multiplicative tweaks on blueprint):

| Archetype | Bluff freq mult | Value bet thicker | 3-bet light | Hero-call freq | Notes |
|---|---|---|---|---|---|
| `unknown` | 1.0 | 1.0 | 1.0 | 1.0 | Pure blueprint. |
| `calling_station` | 0.3 | 1.4 | 0.9 | 1.3 | Don't bluff, value-bet thinner, hero-call. |
| `maniac` | 0.5 | 1.0 | 1.4 | 1.5 | Tighten preflop, trap, hero-call. |
| `nit` | 1.5 | 0.8 | 1.3 | 0.7 | Steal more, fold to aggression. |
| `TAG` | 1.0 | 1.0 | 1.0 | 1.0 | Default — they're playing close to GTO. |
| `LAG` | 0.9 | 1.1 | 1.2 | 1.1 | Tighten, trap, 3-bet wider for value. |
| `ai_generated_naive` | 1.6 | 1.2 | 1.8 | 0.8 | Mechanical-cbet, π·pot bets, never check-raises. See opponent-bot-distribution.md §4.2. |
| `human_coded_naive` | 1.2 | 1.1 | 1.4 | 1.1 | Idiosyncratic sizing, has hand-coded bugs to exploit. See opponent-bot-distribution.md §4.3. |
| `hybrid_ai_human` | 1.4 | 1.15 | 1.5 | 0.95 | AI-naive default, lighter exploit on hand-patched lines. See opponent-bot-distribution.md §4.4. |

These multipliers are the **evolution surface** — the harness mutates these numbers, not the blueprint.

**Bot-origin detector** — `bot/opponent/fingerprint.py` runs every hand and outputs `{p_ai_naive, p_human_naive, p_hybrid, p_serious}` based on bet-size histograms, cbet rates, action-distribution entropy, and within-cluster consistency. High-confidence labels (>0.7, ≥30 hands observed) trigger the bucket-specific exploit table. Low-confidence stays on the default archetype table.

**Bracket-mode toggle** — at submission time (or auto-detected after 30 hands of bracket play), set `BRACKET_MODE=True` to retract exploit deviation toward ±10% of blueprint. Over-exploiting a serious researcher bot is how we get counter-exploited in the bracket. See opponent-bot-distribution.md §5.

### 4.3 Layer 3 — Decision engine

```python
def decide(game_state: dict) -> dict:
    t0 = time.perf_counter()
    try:
        opponent.update_from_log(game_state["action_log"])
        features = features.extract(game_state)
        blueprint_dist = blueprint.lookup(features)
        archetype = opponent.classify(features.opponent_seat)
        exploit_dist = exploit.deviate(blueprint_dist, archetype)
        action = sampler.sample(exploit_dist, features)
        return safety.enforce_legality(action, game_state)
    except Exception:
        return {"action": "fold"}
    finally:
        if time.perf_counter() - t0 > 1.5:
            log_slow_decision(...)  # offline only
```

**Safety net responsibilities:**
- If sampled raise amount < `min_raise_to`, snap to `min_raise_to`.
- If sampled raise amount > `your_stack`, convert to `all_in`.
- If `check` selected but `not can_check`, fold.
- If decision time approaches 1.5 s, short-circuit to a hand-strength-only emergency policy.

## 5. Data flow

```
Compile time (offline, weeks before submission):
 ┌─ Pre-solved ranges (RangeConverter) ──────┐
 ┌─ PHH/IRC hand histories ──────┐           │
 ┌─ Self-play CFR refinement ─────┐          │
                                  ▼          ▼
                            ┌───── Bucketing & quantisation ─────┐
                                       │
                                       ▼
                            ┌── bot/blueprint/_data.py (embedded)──┐

Submission time (sandbox):
  decide(state) ──► extract features ──► blueprint.lookup
                                              │
                                              ▼
                  opponent.update ──► classify ──► exploit.deviate
                                                       │
                                                       ▼
                                              sample ──► safety ──► return
```

## 6. Component contracts

### 6.1 `bot/decide.py`
- Public: `decide(game_state: dict) -> dict`.
- Imports trigger blueprint load (~80–200 ms one-time cost).
- Module globals: `_OPPONENT_STATE: dict[int, OpponentStats]`.

### 6.2 `bot/blueprint/`
- `lookup(features: Features) -> ProbDist` — pure function, ~5 µs target.
- `_data.py` — embedded quantised tables. Never imported except by loader.
- `_loader.py` — base64-decode + `numpy.frombuffer` at module load.

### 6.3 `bot/opponent/`
- `update_from_log(action_log) -> None` — incremental, idempotent on a given log prefix.
- `classify(seat: int) -> str` — returns archetype label (nit/TAG/LAG/calling_station/maniac/default).
- `OpponentStats` — frozen dataclass on read.
- `fingerprint.update(seat, action_log) -> dict` — returns origin probabilities {p_ai_naive, p_human_naive, p_hybrid, p_serious}; routes to bucket-specific exploit table when confidence ≥0.7.

### 6.4 `bot/eval/`
- `equity(hand, board, num_opponents) -> float` — Monte Carlo via `eval7`, configurable iters (default 200, ~1 ms).
- `bucket_hand(hand, board) -> int` — k-means bucket index from precomputed centroids.

### 6.5 `bot/safety.py`
- `enforce_legality(action, state) -> action` — pure, total function. Never raises.
- `time_remaining(t0) -> float` — wall-clock helper.

## 7. Phases

| Phase | Deliverable | Validation gate |
|---|---|---|
| 0 — Setup | Spec + KB + decision log + project skeleton | This document approved |
| 1 — Reference baseline | Bot with hand-tuned heuristics that beats `template/aggressor/mathematician` | >70% win rate vs each in 1000-hand match |
| 2 — Preflop blueprint | 6-position preflop ranges from RangeConverter, lookup integrated | >55% win rate vs `shark` reference |
| 3 — Postflop blueprint | Flop/turn/river bucketing + heuristic policy | No regression vs Phase 2; latency p99 < 200 ms |
| 4 — Opponent model + exploit | Layer 2 wired in, archetype classifier tuned | Beats Phase 3 self in 5000-hand match |
| 5 — Ralph Loop | Evolutionary harness producing daily champions | Champion beats prior champion in 50% of generations |
| 6 — Hardening | Sandbox compliance, time budget, crash safety | Zero crashes, p99 < 200 ms across 10k hands |
| 7 — (stretch) Real-time search | Pluribus-style depth-limited search at leaves | Only if Phase 6 shows ≥1.2 s headroom on >95% of decisions |

## 8. Risks and mitigations

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Embedded blueprint exceeds 256 MB | Medium | Fatal | Quantise to int8; aggressive bucketing; profile early. |
| Decision exceeds 2 s | Medium | Fatal per-hand | p99 budget 200 ms (10× margin); emergency fast-path in safety net. |
| Sandbox blocks `pkgutil.get_data` | Low | Severe | Default to base64-in-source approach; verify with organisers. |
| Self-play overfits to internal population | High | Severe | Adversary-bot zoo (see ralph-loop-design.md) injects diversity every generation. |
| Engine spec changes pre-event | Medium | Variable | Subscribe to repo, weekly check, decision log records assumed contract. |
| Rex's compute can't run blueprint training | Low | Mitigatable | Bootstrap from published ranges; CFR refinement is optional, not required. |

## 9. What "done" looks like for this spec

- [ ] Rex has read this document end-to-end and either approved or marked sections for revision
- [ ] `docs/kb/poker-strategy-kb.md` covers every poker concept this spec references
- [ ] `docs/specs/ralph-loop-design.md` defines the Observe→Test→Improve loop with adversary bots
- [ ] `docs/decisions/DECISION_LOG.md` has an entry for every architecture choice made here
- [ ] No phase-1+ code has been written yet (planning stays ahead of execution)

## 10. References

- [Fullhouse engine repo](https://github.com/uzlez/fullhouse-engine)
- [Pluribus paper](https://www.science.org/doi/10.1126/science.aay2400)
- [Pluribus reimplementations](https://github.com/topics/pluribus)
- [DecisionHoldem (open-source HUNL CFR)](https://github.com/AI-Decision/DecisionHoldem)
- [Potential-Aware EMD abstraction](https://www.cs.cmu.edu/~sandholm/potential-aware_imperfect-recall.aaai14.pdf)
- [PHH dataset (~21M hands)](https://zenodo.org/records/13997158)
- [IRC Poker DB (~10M hands)](http://poker.cs.ualberta.ca/irc_poker_database.html)
- [Free 6-max GTO charts](https://rangeconverter.com/free-poker-charts)
- [ACPC — competition history](http://www.computerpokercompetition.org/)
- [pycfr](https://github.com/tansey/pycfr) · [openCFR](https://github.com/stockhamrexa/openCFR)
- [Bayesian opponent exploitation](https://arxiv.org/pdf/1603.03491)
