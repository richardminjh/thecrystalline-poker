# Spec — Ralph Loop: Observe → Test → Improve

**Status:** Draft v1 · awaiting Rex review
**Date:** 2026-04-25
**Sister doc:** [2026-04-25-poker-bot-design.md](./2026-04-25-poker-bot-design.md)

---

## 1. The loop, in one sentence

A long-running offline process that spawns a population of mutated bots, plays them against a curated adversary zoo, scores by Pareto criteria across multiple win-rate axes, archives Pareto-optimal champions, and re-seeds the next generation from the archive — running indefinitely until submission.

```
                ┌───────────────────────────────────────────────────┐
                │                                                   │
                ▼                                                   │
       ┌──────────────┐    ┌──────────────┐    ┌──────────────┐    │
       │  1. OBSERVE  │ ─► │   2. TEST    │ ─► │  3. IMPROVE  │ ─► │
       │              │    │              │    │              │    │
       │ collect hand │    │ round-robin  │    │ mutate top   │    │
       │ histories    │    │ vs adversary │    │ archive +    │    │
       │ from prior   │    │ zoo + within │    │ inject novel │    │
       │ generation   │    │ population   │    │ candidates   │    │
       └──────────────┘    └──────────────┘    └──────────────┘
```

## 2. Is Observe → Test → Improve the right structure?

**Short answer: yes, with one important addition.**

The structure maps cleanly onto evolutionary game theory:
- **Observe** = data collection (hand histories) — the *evidence base*.
- **Test** = fitness evaluation — the *selection pressure*.
- **Improve** = mutation + reproduction — the *variation*.

What it's missing — and what we add — is **environment design**: who you test *against* matters as much as the testing protocol. A loop that only tests bots against each other gets you a **convergent population** that is locally optimal but blind to off-distribution opponents.

Three things make the loop strong instead of merely active:

1. **Adversary diversity.** A curated zoo of pathological opponents (defined in §5) prevents convergence to local optima.
2. **Multi-objective fitness.** Not just "average win rate" — also win rate vs each adversary type, latency, and robustness to held-out novel opponents. Pareto frontier, not single ranking.
3. **Hard novelty injection.** Every N generations, drop in a fresh hand-coded bot or LLM-synthesised opponent. Forces the population to stay general.

Without these, you get the standard self-play failure mode: bots that beat each other but get crushed in the actual hackathon by something they've never seen.

## 3. The three phases in detail

### 3.1 Observe — collect data the next iteration will need

Before mutating anything, the loop reads the artifacts of the previous generation:

- **Hand histories** from the just-completed tournament (every action, every hand, full state).
- **Per-bot stat sheets** (VPIP/PFR/etc the opponent model would have inferred about each bot).
- **Aggregate leak report** — situations where the current champion lost the most EV (binned by street, board texture, opponent archetype).
- **Latency distribution** per bot — anything pushing the 2 s budget gets flagged.

Output: `harness/archive/gen_NNN/observe/` containing JSON + parquet artifacts that the Test and Improve stages consume.

### 3.2 Test — Pareto-multi-objective fitness evaluation

A round-robin tournament: every bot in the population plays every other bot, plus every bot in the adversary zoo, for a fixed number of hands per pairing.

**Fitness vector** (4 axes, all maximise):

1. `bb_per_100_vs_zoo` — average big blinds won per 100 hands across the adversary zoo. The exploitation axis.
2. `bb_per_100_vs_population` — same metric within the current population. The robustness axis.
3. `worst_case_bb` — minimum BB/100 across all adversaries. Anti-fragility.
4. `latency_p99_inverse` — `1 / p99_decision_ms`. Hard constraint: any bot with p99 ≥ 1500 ms is **disqualified**.

A bot is **Pareto-optimal** if no other bot dominates it on all four axes. The Pareto frontier is what gets archived.

Match length: 200 hands per pairing (matches Swiss qualifier round length, important for opponent-model calibration).

### 3.3 Improve — mutate and re-seed

Three sources of next-generation candidates:

1. **Elitism (50%)** — Pareto-frontier members carry over unmodified.
2. **Mutation (35%)** — copies of frontier members with one or more parameters perturbed.
3. **Crossover + novelty (15%)** — swap exploit-deviation tables between frontier members; inject fresh hand-coded or LLM-synthesised candidates from the adversary zoo.

**What gets mutated** (the search space — narrow by design):
- Exploit-deviation multipliers per archetype (the table in §4.2 of the main spec).
- Archetype classification thresholds (VPIP cutoffs, hand-count confidence thresholds).
- Bet-sizing distribution — which fraction of pot to use for value/bluff in each pot type.
- Bluff-frequency baseline.
- 3-bet light frequency vs nit-classified opponents.

**What does NOT get mutated:**
- The blueprint policy itself (Layer 1). Blueprint is the safety floor.
- Hand-evaluation code.
- Safety-net code.

Mutation operators:
- Gaussian perturbation on continuous parameters (σ adapted to current best).
- Categorical resample on discrete switches.
- "Big mutation" 5% of the time: σ × 5 to escape local optima.

## 4. Why the search space is narrow

A bot has potentially thousands of tunable parameters. Mutating all of them would be a random walk through a 10000-dimensional space with no signal. Restricting evolution to the **exploit-deviation layer** (~50 parameters) means:

- Fitness gradient is informative — a single 200-hand match resolves most mutations.
- Pathological bots (always-fold, always-all-in) are impossible by construction; the blueprint floor enforces sane play.
- Generations are cheap: one tournament resolves a generation in minutes, not hours.

This is the **single most important design choice** in the harness. It's why the loop works.

## 5. The adversary zoo

Hand-curated opponents. Each one stresses a different axis. Population must beat all of them.

| Adversary | Strategy | What it tests |
|---|---|---|
| `Reference-Template` | The reference template bot (pocket pairs + pot odds) | Floor: must beat naive players |
| `Reference-Aggressor` | Always raises | Exploitation of pure aggression |
| `Reference-Mathematician` | Calls only at 3:1 pot odds | Exploitation of calling stations |
| `Reference-Shark` | Position-aware tight value bettor | Fight against mid-tier opponents |
| `Preflop-Only` | Decides preflop based on equity, then folds postflop | **Tests preflop strength in isolation** |
| `Preflop-Pluribus` | Pluribus-style preflop ranges, hand-strength postflop | Strong preflop opponent |
| `Calling-Station-Pure` | Never folds postflop with any pair or draw | Hyper-exploit case |
| `Maniac-Pure` | 3-bets and barrels every street | Aggression overload |
| `Nit-Pure` | Plays only top 8% of hands, no bluffs | Tight passive — must steal blinds |
| `GTO-Purist` | Best-effort blueprint with no exploit deviation | Self-play robustness check |
| `Level-1-Exploiter` | Models *us* as GTO and best-responds | **Meta-game: tests level-k stability** |
| `Level-2-Exploiter` | Models us as Level-1 exploiter and best-responds | Deeper meta-game |
| `Random-Legal` | Uniform over legal actions | Sanity floor; should crush this |
| `Mirror-Yesterday` | Yesterday's champion, frozen | Anti-regression check |
| `LLM-Synthesised-Weekly` | Bot generated from a weekly LLM prompt asking "design a bot that beats current champion" | Out-of-distribution novelty |
| `AI-GPT4o-v1/v2/v3` | OpenRouter: GPT-4o asked "write a poker bot for fullhouse-engine" | **Models the actual median field opponent** |
| `AI-Claude-Sonnet-v1/v2/v3` | Same prompt, Claude 3.5 Sonnet | Different LLM-prior bot distribution |
| `AI-Gemini-v1/v2/v3` | Same prompt, Gemini 1.5 Pro | Different LLM-prior bot distribution |
| `AI-Llama-v1/v2/v3` | Same prompt, Llama 3.3 70B | Open-source LLM tier |
| `AI-Qwen-Coder-v1/v2/v3` | Same prompt, Qwen 2.5 Coder 32B | Code-specialised LLM tier |
| `AI-DeepSeek-v1/v2/v3` | Same prompt, DeepSeek V3 | Cheap-tier LLM most students will use |
| `AI-Adversarial-Weekly` | LLM asked "build a bot that exploits typical AI-generated poker bots" | Counter-exploit probe |
| `Human-PotOdds-v1..v4` | Hand-written human-archetype bot — pure pot-odds + Sklansky groups | Models human-coded naive bucket |
| `Human-Buggy-v1..v4` | Hand-written human bot with intentional leaks (off-by-one pot odds, infinite-call etc.) | Models human-coded with bugs |
| `Human-LLMSynth-v1..v4` | LLM prompted "you're a CS student who plays poker, write a bot the way you'd think" | Models hybrid/human-feel bucket |
| `Hybrid-Patched-v1..v10` | Take an AI bot, prompt LLM to patch one specific leak, re-submit | **The most realistic synthetic field opponent** |

**Critically: the `Preflop-Only` and `Preflop-Pluribus` adversaries directly satisfy Rex's request.** A bot that wins big preflop but folds every flop is a strong probe for whether our preflop blueprint is calibrated. If our champion can't beat `Preflop-Only` by a comfortable margin, our preflop ranges are wrong.

The `Level-1-Exploiter` and `Level-2-Exploiter` are the meta-gaming probes Rex asked for. They test whether our population is robust to opponents that *model us back*.

**The `AI-*` and `Human-*` and `Hybrid-*` blocks (~50 adversaries) are the most important addition.** We are not playing humans at the table — we are playing **bots programmed by humans, by AI assistants, and by hybrid workflows of both**. By manufacturing each bucket of the field distribution ourselves (LLMs via OpenRouter, hand-written human archetypes, AI-bots-with-human-patches), we **train the harness against the actual field distribution**, not against a hypothetical one. See [../kb/opponent-bot-distribution.md](../kb/opponent-bot-distribution.md) for the full thesis. Re-generate the AI block weekly — LLMs are non-deterministic and the prompt-output distribution drifts. The human and hybrid blocks are stable but expand whenever we identify a new common-mistake pattern.

## 6. Algorithm — concrete pseudocode

```python
# harness/ralph_loop.py

POP_SIZE = 32
ZOO_SIZE = 15
HANDS_PER_PAIRING = 200
GENERATIONS = float("inf")  # run until manually stopped or submission day

def main():
    population = seed_population_from_blueprint(POP_SIZE)
    archive = ParetoArchive()

    for gen in itertools.count():
        # 1. OBSERVE
        observations = collect_observations(prior_archive=archive, gen=gen)

        # 2. TEST
        opponents = population + ADVERSARY_ZOO
        results = round_robin(population, opponents, HANDS_PER_PAIRING)
        fitnesses = [compute_fitness(bot, results) for bot in population]

        # 3. IMPROVE
        archive.update(population, fitnesses)
        survivors = archive.pareto_frontier()
        population = next_generation(
            survivors=survivors,
            elitism=0.50,
            mutation=0.35,
            novelty=0.15,
            observations=observations,
        )

        snapshot(gen, population, archive, results)
        report_progress(gen, archive)
```

## 7. Why this is "the best way to fine-tune the model"

Two honest qualifications first:

**(a) Pure CFR self-play would in theory produce stronger play.** The Annual Computer Poker Competition has been won every year by CFR-derived bots. But "in theory" hides 6+ months of dedicated training compute and a research-grade engineering effort to handle 6-max NLHE abstraction. We are not Sandholm's group.

**(b) Reinforcement learning (e.g., neural fictitious self-play) is competitive with CFR but harder to debug and even hungrier for compute.** Same answer.

Given those, **for our budget**, the loop above is strong because:

1. **The blueprint is the floor**, not the ceiling. We never play worse than published 6-max GTO ranges. That's already a top-quartile baseline.
2. **Evolution targets the exploit layer where the gradient is dense.** Most hackathon entrants will be naive — exploitation, not GTO refinement, is where EV lives.
3. **The adversary zoo prevents the most common self-play failure mode** (population convergence to mutual best-response, blind to off-distribution).
4. **Pareto-multi-objective fitness** keeps us from optimising for one match style at the expense of others. Robustness is a first-class citizen.
5. **The novelty injection axis** keeps the loop honest. A champion that beats yesterday's champion isn't enough — it has to beat a fresh hand-coded opponent it hasn't seen.

If we had unlimited compute we'd add full CFR offline blueprint refinement. We can do that as Phase 7 if the loop saturates.

## 8. Extranneous strategies — Rex's specific asks

**Preflop-only adversary:** included as `Preflop-Only` and `Preflop-Pluribus` in §5. Direct test of preflop strength.

**Meta-gaming bot strategies that test the model:** `Level-1-Exploiter` and `Level-2-Exploiter` in §5. Plus `Mirror-Yesterday` (anti-regression) and `LLM-Synthesised-Weekly` (novelty injection). The harness explicitly stress-tests robustness, not just exploitation.

**Other variants the harness supports** (cheap to add):
- **Postflop-Only** — fixed preflop ranges, mutated postflop strategy. Isolates postflop search.
- **Position-Specific** — bots that only ever play SB/BB. Tests position-aware policy.
- **Stack-Depth Specialist** — bots tuned for short-stack vs deep-stack ICM-like situations.
- **Rake-Aware** — if Quadrature publishes rake, mutate sizing to optimise post-rake EV.
- **Exploit-Specific Champion** — a separate Pareto archive optimised purely for `bb/100 vs Reference-Aggressor`. Useful if Day-1 Swiss reveals the field is heavily-aggressive.

## 9. Operational details

**Where the loop runs:** local machine first (Rex's box). Migrate to a cloud VM if generation time exceeds 30 min. Compute target: 1 generation per ~10 min.

**Persistence:**
- `harness/archive/gen_NNN/` — full snapshot per generation (population pickles, results JSON, observation parquet).
- `harness/archive/champion.py` — the current best bot, copy of `bot/decide.py` ready to submit.
- `harness/archive/REPORT.md` — auto-updated dashboard of generation-over-generation progress.

**When the loop stops:**
- Manually, when Rex submits.
- Automatically, if 20 consecutive generations show no Pareto-frontier expansion (saturation).
- Automatically, if any adversary suddenly dominates (signals zoo update needed).

**Compute estimate:**
- POP_SIZE × (POP_SIZE + ZOO_SIZE) pairings × 200 hands ≈ 32 × 47 × 200 ≈ 300k hands per generation.
- Each hand ≈ 2–8 decisions per player. With p99 200 ms target and parallelism, ~10 min/gen on a modern laptop.

## 10. What "done" looks like

- [ ] Rex has read this document and approved or marked revision points
- [ ] `harness/ralph_loop.py` runs end-to-end through 5 generations on dev machine
- [ ] All 15 adversary zoo bots exist as runnable Python modules
- [ ] Pareto archive successfully grows over 5 generations
- [ ] `harness/archive/REPORT.md` auto-renders with progress charts

---

## Decision: yes, the structure is right.

Observe → Test → Improve is the right shape **provided the test environment is engineered to prevent local-optimum convergence**. The adversary zoo is not optional decoration — it is the engineering choice that turns this from "self-play gym" into "actual competitive selection". Without the zoo, the loop produces a locally-strong population that may lose badly to anything novel. With it, the loop produces a population that is robust by construction.
