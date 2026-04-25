# The Opponent Distribution — what we're actually playing

**Status:** Draft v2
**Date:** 2026-04-25
**Supersedes:** earlier "AI-only" framing — corrected per Rex's clarification.

---

## 1. The thesis

400+ entrants. Top 32 advance. We are NOT playing humans at the table — we are playing **bots that humans and AI assistants programmed**. The field is a mix of:

- **Human-coded bots** — written from scratch by entrants reading the README. Quality ranges from a 30-line pot-odds heuristic to a serious CFR implementation.
- **AI-generated bots** — entrants prompted GPT/Claude/Gemini and submitted what came out, often with light edits.
- **Hybrid bots** — human scaffolds with AI-filled internals, or AI scaffolds with human tuning. The most common case in practice.

These three buckets have **different exploit signatures**. A bot tuned only for "AI-generated naive" leaves money on the table against the human-coded population, and vice versa. We need both fingerprints, both exploit tables, and a robust default for ambiguous cases.

## 2. Estimated field composition

| Bucket | % field | Origin | What they actually built |
|---|---|---|---|
| **Human-coded naive** | 20–30% | First-time poker coder, no AI assist or minimal | Pot odds + hand strength + maybe Sklansky groups. Heuristics often arithmetically wrong. |
| **AI-generated naive** | 25–35% | Prompted an LLM once, submitted output | Looks templated — mechanical cbet, π·pot bet sizes, no bluffing. |
| **Hybrid (AI + tuning)** | 20–30% | Iterated 2–10 times with an LLM, hand-tuned a few values | Dominant in practice. Inherits AI-naive structure with one or two patched leaks. |
| **Hand-coded heuristic** | 8–15% | Human read poker theory and coded carefully | Position-aware ranges, real bluff frequencies, sometimes opponent modelling. |
| **Researcher / serious** | 3–8% | Quant intern, ex-poker player, CFR enthusiast | Could include published CFR code or strong custom blueprint. |
| **Joke / abandoned** | 2–5% | Submitted template unchanged or one-line bot | Free chips. |

**The qualifier (Swiss, 600 hands)** is dominated by buckets 1, 2, 3, and 6. Exploitation EV >> GTO EV.

**The bracket (top 32)** is dominated by buckets 4 and 5. Exploitation EV ≈ GTO EV, and over-exploitation is dangerous.

## 3. Two distinct fingerprints

### 3.1 AI-generated fingerprint
- Bet sizes are exactly π · pot, 0.75 · pot, 0.5 · pot, or `int(pot * 0.66)` — common LLM defaults.
- Cbet flop at >95% as preflop aggressor.
- Folds to 3-bet at >70%.
- Never check-raises across 50+ flop opportunities.
- Cookie-cutter logic visible in the action distribution (very low entropy in any given state cluster).
- Decision-time variance is moderate (LLM produces uniform-complexity logic). We can't observe opponent latency directly, but we can observe their action *consistency* — naive AI bots are highly consistent.

### 3.2 Human-coded fingerprint
- Bet sizes idiosyncratic — `1.4×`, `1.7×`, `2.3×` BB etc., reflecting one specific human's choice.
- Bugs: occasional all-ins on flop with bottom pair, calls a 4-bet with K2o, etc. Bimodal/erratic.
- Range deviations cluster — humans mis-remember Sklansky groups in identifiable ways (often loose with KQo, tight with small suited connectors).
- Action distribution entropy is **high** in cold spots (humans add randomisation by hand-writing branches), low in hot spots they thought hard about.
- Specific leaks tend to be the *opposite* of LLM leaks — humans 3-bet too tight (fear), LLMs 3-bet at default-template frequency.

### 3.3 Hybrid fingerprint
- AI-naive structure + 1–2 obviously hand-patched conditionals.
- Patched cases are typically: "fold to 3-bet from BB", "call all-in only with top 5%", "open-raise wider in late position".
- Identification: looks AI-naive in 90% of decisions, deviates sharply in specific pre-defined situations.

## 4. The exploit playbook

### 4.1 Cross-bucket invariants (true of ~70%+ of the qualifier field)

| Invariant | Frequency | Exploit |
|---|---|---|
| No bluff-catch with bottom pair | ~90% | Multi-barrel bluffs work |
| No 3-bet bluff range | ~75% | If they 3-bet, believe them |
| No turn check-raise | ~85% | Free turn cards are cheap |
| Mechanical cbet | ~65% | Float in position, steal turn |
| No board-texture awareness | ~55% | Bet bigger on connected boards |
| No position-based ranges | ~70% | Steal blinds wider |
| No stack-depth awareness | ~80% | Apply ICM-like pressure |
| No opponent modelling | ~85% | Our opponent model has zero counter-pressure |

These invariants drive the **default exploit table** — applied whenever the opponent's bucket label is uncertain.

### 4.2 AI-generated specific exploit

| Action | Multiplier vs default |
|---|---|
| Bluff frequency | × 1.6 |
| 3-bet light | × 1.8 |
| Float cbets | × 1.5 |
| Multi-barrel bluffs | × 2.0 |
| Hero call | × 0.8 (they don't bluff) |
| Value bet thinner | × 1.2 |

### 4.3 Human-coded specific exploit

| Action | Multiplier vs default |
|---|---|
| Bluff frequency | × 1.2 (humans add some folding range) |
| 3-bet light | × 1.4 |
| Float cbets | × 1.3 |
| Hero call | × 1.1 (humans sometimes write a bluff line) |
| Adapt to bug — call wider | × 1.3 (humans have bugs we can hero-call into) |
| Value bet thinner | × 1.1 |

### 4.4 Hybrid specific exploit

Inherit AI-generated table but **lower the magnitude by 30% on whichever lines appear hand-patched**. If the bot 3-bets at 5% (a hand-patched conservative value), don't punish that line — punish everything else.

## 5. Bracket mode — when to retract

The bracket of 32 is bucket 4 and 5 territory. Over-exploiting a serious opponent gets us counter-exploited.

**Toggle behaviour:**
- Submission flag `BRACKET_MODE`. When true, all exploit multipliers are clamped to `[0.95, 1.05]`. Effectively pure blueprint with cosmetic deviation.
- Auto-detection: if opponent doesn't trigger any fingerprint in 30 hands AND their decision distribution is close to blueprint (KL-divergence under threshold), set `BRACKET_MODE=True` for that pairing.
- This is **the meta-game level-k stability anchor.** A Level-2 exploiter beats a Level-1 exploiter by reading them as exploiters. Bracket mode is "look like a Level-0 GTO bot to anyone modelling us back."

## 6. Empirical bot generation

Test set has three streams. All feed the adversary zoo (see `docs/specs/ralph-loop-design.md` §5).

### 6.1 AI bots via OpenRouter

For each model in `[gpt-4o, gpt-4o-mini, claude-3-5-sonnet, claude-3-5-haiku, gemini-1.5-pro, llama-3.3-70b, qwen-2.5-coder-32b, deepseek-v3]`:

1. Prompt: "Write a Python poker bot for the Fullhouse engine at github.com/uzlez/fullhouse-engine. The bot must implement `decide(game_state) -> action_dict`. Make it competitive."
2. Save → `harness/opp_bots/ai/<model>_v1.py`.
3. Follow-up: "make it stronger" → `_v2.py`. Repeat → `_v3.py`.

Estimated cost: ~$2 OpenRouter credits. Re-run weekly.

### 6.2 Human-coded bots — synthesise from priors

We don't have access to real human submissions, so we manufacture realistic ones. Two methods:

1. **Hand-write 8–12 archetypal human bots** based on common-mistake patterns (overvaluing top pair, calling too wide vs 3-bet, mechanical position play, off-by-one bugs in pot-odds calc). Each is 50–150 lines of Python with one or two intentional leaks. Saved to `harness/opp_bots/human/`.
2. **LLM-as-human** — prompt an LLM with: *"You are a CS student who has played 200 hours of poker but never coded a bot before. Write a Python bot for the Fullhouse engine. Don't use sophisticated game theory — code it the way you'd actually think about poker decisions at the table."* Output is a different distribution from the "make it competitive" prompt — closer to the human-coded bucket.

### 6.3 Hybrid bots — the most realistic test

Take any AI bot from §6.1 and a human-style patch from §6.2. Splice. Run.

Procedure:
1. Take `harness/opp_bots/ai/claude_v1.py`.
2. Prompt LLM: "This bot has a leak — it folds to 3-bet at >70%. Patch only that single leak. Don't refactor anything else."
3. Save patched version → `harness/opp_bots/hybrid/claude_v1_patch1.py`.

Repeat for ~10 unique leak patches. Each patched variant goes in the zoo.

This is **the most realistic synthetic field** we can build without access to the actual submissions.

## 7. Detector module

`bot/opponent/fingerprint.py` runs every hand and updates per-seat probabilities:

```python
def update_fingerprint(seat, action_log) -> dict:
    """
    Returns {p_ai_naive, p_human_naive, p_hybrid, p_serious}
    based on observed actions. Updates in place. Probabilities sum to 1.
    """
```

Inputs:
- Bet-size histogram (modal sizes — π·pot is AI tell, idiosyncratic is human tell).
- Cbet rate.
- 3-bet defence rate.
- Check-raise frequency.
- Action-distribution entropy in clustered states (low = AI-naive, high = human or serious).
- Within-cluster action consistency (a "if hand_strength > 0.7: raise" bot is perfectly consistent — naive-AI tell).

Output drives **bucket routing** in the exploit layer. High-confidence labels (>0.7) trigger the bucket-specific table. Low-confidence stays on the default table.

## 8. Risks & mitigations

| Risk | Likelihood | Mitigation |
|---|---|---|
| LLMs improve, our AI-bot priors go stale | High | Re-run §6.1 weekly until submission. |
| Human-coded buckets we modelled don't match the actual field | Medium | Default exploit table is conservative; auto-detect drops to default when fingerprint confidence is low. |
| Detector mis-classifies a serious bot as naive → over-exploit → lose | Medium | Confidence threshold ≥0.7; bracket-mode auto-engages when ambiguous. |
| Quadrature attracts unusually serious field (lots of researchers) | Low | Bracket-mode flag ships disabled but auto-toggles in early hands. |
| We over-fit to our synthetic zoo and the real field is different | Medium-High | Mandatory novelty injection every 5 generations; `LLM-Synthesised-Weekly` adversary specifically defends against this. |
| Human-bot synthesis is too clean and misses real-world bugs | Medium | Manually write at least 4 bots with intentional, identifiable bugs (off-by-one in pot odds, infinite-call against any aggression, etc.). |

## 9. Why this is the highest-EV insight in the project

Two reasons:

1. **Quantitatively.** Buckets 1+2+3+6 are 60–80% of the qualifier field. A bot with the right exploit table for that population wins big. A bot tuned only for the four reference bots leaves most of the field's EV on the table.
2. **Reproducibly.** We can manufacture our test set from the same prompt-LLM pipeline our opponents use, plus a synthesised distribution of human-coded mistakes. The other strategy axes (blueprint, opponent model, evolution, level-k, abstraction) are necessary baseline. **Modelling the actual opponent distribution is the differentiator.**

Other competitors will tune against the four reference bots. We tune against a synthesised approximation of the real field — both human-coded and AI-generated.
