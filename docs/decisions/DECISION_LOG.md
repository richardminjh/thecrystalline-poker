# Decision Log

Every non-trivial design choice. Append-only. Most recent first.

## 2026-04-25-16 — Equity comparison was inverted (FIX)
**Context:** `bot/eval/equity.py:equity_vs_random` returned the inverse of true equity. AA preflop returned 0.151 instead of 0.85; AA on a dry flop returned 0.13 instead of 0.92. Every postflop equity-driven decision was wrong: bot folded sets, value-bet trash.
**Cause:** Single inverted comparison. `eval7.evaluate` returns higher = stronger; the function used `if my < their: wins += 1`.
**Fix:** Changed `<` to `>` at equity.py:33. Updated misleading comment.
**Verification:** Added `tests/test_equity.py` with 4 regressions (AA preflop, 72o preflop, AA on dry flop, cache parity). All fail before fix, pass after.
**Faceoff impact (10 seeds, 200 hands each):**
  - vs Shark:        before −220 (single seed) → after **+1,597 avg**, 8/10 wins
  - vs Aggressor:    before bust in 8h → after **+2,000 avg**, 6/10 wins (variance high — every match all-in flips)
  - vs Mathematician: **+140 avg**, 5/10 wins (essentially a wash)
  - vs Template:     **−1,130 avg**, 6/10 wins (LOSING TO A BOT THAT ONLY PLAYS AA/KK)
**Open issues exposed by this fix:** Template result strongly suggests c-bet logic being dead (`_was_preflop_aggressor` always False due to action_log filter bug) is now the dominant leak. We open AKs preflop, Template calls with junk, hand checks down, Template's random hand beats AK-high. Next: fix action_log filters.
**Reversibility:** trivial (revert single character).

---

## 2026-04-25-15 — Big-bet preflop guard added after vs-aggressor benchmark
**Context:** Initial RexFold-v1 lost ~50% of matches vs The Aggressor (random 70%-frequency raises 2-4x min). Calling pre with hands like 22-77 in `_CALL_VS_OPEN` lost too many all-in flips before the opponent model could classify the maniac.
**Decision:** Added a pre-classification guard: if `amount_owed / your_stack > 25%` and opponent unclassified, narrow calling range to top 8% (AA-TT, AKs, AKo, AQs).
**Reversibility:** trivial — single block in `bot/decide.py`.
**Triggers for revisit:** if Ralph Loop evolution finds the threshold should be tighter or wider.

---

## 2026-04-25-14 — In-process arena replaces engine sandbox runner on Windows
**Context:** Engine `sandbox/runner.py` uses `signal.SIGALRM` which doesn't exist on Windows — match.py spawned subprocesses but they crashed with `[Errno 22]`.
**Options considered:**
- A) Run all dev work in WSL/Linux
- B) Patch the engine's runner.py
- C) Write our own in-process driver bypassing the subprocess sandbox entirely
**Decision:** C. `harness/arena.py` loads bot modules in-process via importlib, drives `PokerEngine.start_hand` / `apply_action` directly, enforces wall-clock budget per bot via timing instrumentation. Faster too — no subprocess overhead. Real submission still runs in Docker on the hackathon's Linux box.
**Reversibility:** trivial — engine is unmodified.
**Triggers for revisit:** if Ralph Loop wants real timeout enforcement (currently we measure latency post-hoc; bot is supposed to self-budget).

---

## 2026-04-25-13 — eval7 -> treys shim at user site-packages
**Context:** `eval7 0.1.7` requires MSVC C++ build tools to compile on Windows / Python 3.13; no prebuilt wheel exists. Engine + reference bots all `import eval7`.
**Decision:** Wrote a `treys`-backed `eval7` shim at `~/AppData/Roaming/Python/Python313/site-packages/eval7/__init__.py` exposing `Card`, `evaluate`, `handtype`. Royal flush score corrected to treys class 0. Verified with smoke tests. Real submission runs Linux Docker where genuine `eval7` is installed.
**Reversibility:** trivial — delete the shim package.
**Triggers for revisit:** never; only relevant for local Windows development.

---

## 2026-04-25-12 — Multi-seed averaging in round-robin
**Context:** First benchmark vs aggressor: bot won 100-hand match by +10000, but 200-hand match got busted by +10000 the other way. All-in flips create huge per-match variance.
**Decision:** `harness/arena.py:round_robin` now defaults to `n_seeds=3` per pairing; each pairing's delta is averaged across 3 seeded decks. Ralph Loop uses 2 seeds (cheaper) since fitness aggregates across the full zoo.
**Reversibility:** trivial.
**Triggers for revisit:** if Ralph Loop signal-to-noise demands more seeds, increase to 5.

---

## 2026-04-25-11 — Adversary zoo covers BOTH human-coded AND AI-generated buckets
**Context:** Rex's clarification: the field is bots programmed by humans, by AI assistants, and by hybrid workflows of both. Earlier framing was AI-only.
**Options considered:**
- A) AI-generated zoo only (under-models the human-coded bucket)
- B) Hand-written human archetypes only (under-models AI defaults)
- C) Three streams: AI via OpenRouter + hand-written human archetypes + LLM-as-CS-student + hybrid (AI bot with human patch)
**Decision:** C. Three streams feed the adversary zoo, three exploit-table rows (`ai_generated_naive`, `human_coded_naive`, `hybrid_ai_human`), and a fingerprint module routes per-opponent. Doc renamed to `opponent-bot-distribution.md` (was `ai-bot-distribution.md`).
**Reversibility:** trivial.
**Triggers for revisit:** if real-field rollout shows one bucket is much rarer than estimated; rebalance fingerprint priors.

---

## 2026-04-25-10 — Manufacture the adversary distribution via OpenRouter
**Context:** Field's strategy distribution is partly the output of GPT/Claude/Gemini given a "build a poker bot" prompt.
**Options considered:**
- A) Tune exploit layer against the four reference bots only (what most competitors will do)
- B) Hand-write a few "AI-archetype" mock bots based on intuition
- C) Generate actual AI bots via OpenRouter from 8 frontier LLMs × 3 iterations and put them all in the adversary zoo
**Decision:** C. Highest-EV reproducibility win — we can literally manufacture our test set. Re-generate weekly. Budget ~$2 in API credits. Documented in `docs/kb/opponent-bot-distribution.md` §6.1.
**Reversibility:** trivial (zoo entries are just Python files).
**Triggers for revisit:** if OpenRouter access fails; if frontier LLMs ship a major capability jump pre-event (re-baseline immediately).

---

## 2026-04-25-09 — Add `ai_generated_naive` / `human_coded_naive` / `hybrid_ai_human` archetypes + bracket-mode toggle
**Context:** Standard archetype classifier (nit/TAG/LAG/fish/maniac) was tuned for human-at-table behaviour. We're playing programmed bots whose fingerprint differs by author origin (LLM, human, hybrid).
**Decision:** Add `bot/opponent/fingerprint.py` outputting `{p_ai_naive, p_human_naive, p_hybrid, p_serious}` + three exploit-table rows + bracket-mode flag that retracts exploitation when facing serious opponents. High-confidence (>0.7) routes to bucket-specific table; otherwise default.
**Reversibility:** medium — detector and toggle are isolated modules.
**Triggers for revisit:** if false-positive rate (mis-classifying serious bots as naive) exceeds 5%.

---

## 2026-04-25-08 — Adopt Pluribus-style depth-limited search ONLY if profiling allows
**Context:** Real-time CFR search at decision time vs pure blueprint lookup.
**Options considered:**
- A) Pure blueprint lookup (cheap, fast, brittle to off-tree situations)
- B) Pluribus-style depth-limited search using the blueprint at leaves (~1s/decision in published results, on much beefier hardware than 0.5 CPU)
- C) Blueprint + opponent-model exploit deviation only (no game-tree search)
**Decision:** C for the v1 submission. Re-evaluate B post-Phase 4 if profiling shows we have ≥1s of budget headroom on ≥95% of decisions. Search is a Phase-7 stretch, not a baseline.
**Reversibility:** easy — search is additive over the blueprint.
**Triggers for revisit:** if internal champion plateau persists after 50 evolutionary generations, search is the next axis.

---

## 2026-04-25-07 — Evolutionary harness mutates exploit-layer parameters, NOT raw weights
**Context:** Where in the architecture does evolution operate?
**Options considered:**
- A) Mutate raw blueprint policy weights (huge search space, breaks GTO floor)
- B) Mutate exploit-layer thresholds and deviation magnitudes (narrow, well-defined)
- C) Mutate hand-crafted heuristic coefficients only (no blueprint at all)
**Decision:** B. The blueprint provides a verified-strong floor; evolution searches the smaller, more meaningful space of "when and how much to deviate". Prevents the population from drifting into pathological strategies.
**Reversibility:** medium — would require harness rewrite to expand the search space later.
**Triggers for revisit:** if every evolved bot converges to "never deviate" (i.e., exploit layer adds nothing), expand search to blueprint mixing weights.

---

## 2026-04-25-06 — Drop emoji prompt-injection vector
**Context:** Rex's initial brief listed emoji-encoded prompt injection as an exploit.
**Options considered:**
- A) Build it on speculation that the engine has a hidden chat channel
- B) Verify the engine first, drop if no channel exists
**Decision:** B. README and engine inspection confirm action-only interface. No string output reaches the opponent. Vector is dead. Future sessions: do not resurrect this.
**Reversibility:** trivial — would re-enable if rules change.
**Triggers for revisit:** if Quadrature publishes rule changes adding a chat/banter channel before submission.

---

## 2026-04-25-05 — Drop timing-based signaling
**Context:** Rex's brief listed timing calculations as a strategy axis.
**Options considered:**
- A) Use decision latency as a covert channel
- B) Drop — opponent doesn't observe our latency
**Decision:** B. The driver, not the opponent bot, sees timing. Even if we wanted, we'd be signaling to the referee, not to the adversary.
**Reversibility:** trivial.
**Triggers for revisit:** none plausible.

---

## 2026-04-25-04 — Embed all pre-computed data as Python constants, not files
**Context:** "No file I/O at runtime" — how do we ship a 50–150 MB blueprint?
**Options considered:**
- A) Read `.npy` from disk at module import (probably allowed, but ambiguous)
- B) `pkgutil.get_data` to read bundled package data (probably allowed)
- C) Embed as base64-encoded bytes in a `.py` literal, decode at module load
**Decision:** C as the safe default for v1. Migrate to A/B once we confirm with organisers. Tradeoff: ~33% size inflation from base64, fully deterministic and unambiguous about file I/O.
**Reversibility:** easy — swap the loader.
**Triggers for revisit:** organiser confirmation that pickled-bundle reads are allowed.

---

## 2026-04-25-03 — Hand evaluator: eval7 primary, treys fallback
**Context:** Need a fast 7-card evaluator for runtime equity calculations.
**Options considered:**
- A) `eval7` — fastest pure-Python evaluator with C extension
- B) `treys` — slower but more idiomatic API
- C) Roll our own with NumPy
**Decision:** A for hot paths, B for one-off feature extraction. C is YAGNI.
**Reversibility:** trivial.
**Triggers for revisit:** if `eval7` proves to have an install-time issue in the sandbox.

---

## 2026-04-25-02 — Architecture: hybrid blueprint + exploit + evolutionary tuning (Option C)
**Context:** Three approaches considered: pure blueprint (A), pure exploit heuristics (B), or hybrid with evolution (C).
**Options considered:**
- A) Compressed blueprint only — robust, expensive to train, less adaptive
- B) Pure heuristic + opponent model — cheap, devastating vs naive bots, loses to top 32
- C) Hybrid: blueprint floor + exploit layer + offline evolutionary tuning
**Decision:** C. Blueprint provides a robust floor for unknown opponents; exploit layer captures the long tail of naive entrants; evolutionary tuning lets us discover non-obvious deviation parameters via self-play. Matches Rex's "evolutionary game theory" intuition. Most expensive in compute but compute is cheap.
**Reversibility:** medium — could fall back to A if evolution fails to converge.
**Triggers for revisit:** if Phase 4 shows evolution doesn't beat hand-tuned defaults.

---

## 2026-04-25-01 — Rex has full autonomy; Claude decides
**Context:** Rex stated "I don't know anything about Poker; just decide and think autonomously with the design."
**Decision:** Claude makes architectural decisions and logs each one in this file. Rex reviews via the spec + KB + decision log, not real-time questioning. Domain knowledge encoded in `docs/kb/poker-strategy-kb.md` so Rex can audit any decision later.
**Reversibility:** trivial — Rex can override any decision.
**Triggers for revisit:** Rex disagrees with a logged decision.
