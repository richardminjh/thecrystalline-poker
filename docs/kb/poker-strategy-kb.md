# Poker Strategy Knowledge Graph

**Purpose:** TheCrystalline does not know poker. This file is the canonical strategy reference. Every concept the bot relies on is defined here, with cross-links forming a Zettelkasten-style graph. If a future Codex session needs to reason about a poker decision, it reads here, not its training data.

**Convention:** each section is a self-contained "atomic note" with a heading, definition, and `→` links to related concepts. Most sections are <150 words.

---

## A. Game basics

### A1 — No-Limit Texas Hold'em (NLHE), 6-max
Six players. Each gets two **hole cards** (private). Five **community cards** revealed in three betting rounds: three on the **flop**, one on the **turn**, one on the **river**. Best 5-card hand from 7 (2 hole + 5 community) wins. Betting is no-limit — any chip stack can be wagered at any time. Two **blinds** post forced bets each hand: Small Blind (SB) and Big Blind (BB).

→ A2 (positions), A3 (streets), A4 (hand rankings).

### A2 — Positions (6-max)
Acting order from earliest to latest:
1. **UTG** (Under The Gun) — first to act preflop, worst position.
2. **MP** / **HJ** (Hijack) — middle.
3. **CO** (Cutoff) — second-best position.
4. **BTN** (Button) — best position. Acts last postflop.
5. **SB** (Small Blind) — worst postflop position (acts first).
6. **BB** (Big Blind) — acts last preflop, second-worst postflop.

**Position dominates strategy.** Tighter ranges in early position; wider in late. → C1 (preflop ranges).

### A3 — Streets
- **Preflop** — before any community cards. Each player has 2 hole cards.
- **Flop** — first 3 community cards.
- **Turn** — 4th community card.
- **River** — 5th community card. Last betting round before showdown.

→ A4 (hand rankings), F1 (board texture).

### A4 — Hand rankings (5-card poker, high to low)
1. Straight flush (5 in sequence, same suit).
2. Four of a kind.
3. Full house (3 + 2).
4. Flush (5 same suit, not in sequence).
5. Straight (5 in sequence, mixed suits).
6. Three of a kind ("set" if matched with pocket pair).
7. Two pair.
8. One pair.
9. High card.

→ B2 (equity), F1 (board texture).

---

## B. Math primitives

### B1 — Pot odds
Ratio of `amount_to_call : (pot + amount_to_call)`. If pot is 80 and we must call 20, pot odds are `20 / 100 = 20%`. **Call profitable iff equity > pot odds.**

→ B2 (equity), C2 (continuing range).

### B2 — Equity
Probability our hand wins at showdown given current information. Computed via Monte Carlo simulation against opponent's range. Example: AKo on a 7♠2♦5♣ flop has ~40% equity vs random hand. We use `eval7` for Monte Carlo equity in `bot2/equity.py`.

→ B1 (pot odds), B3 (EV), F2 (range vs hand).

### B3 — Expected Value (EV)
EV of an action = `Σ (p(outcome) × value(outcome))`. EV of fold = 0 (we lose nothing additional). EV of call = `equity × pot_after_call - (1 - equity) × call_amount`. Decisions that maximise EV win poker.

→ B1, B2.

### B4 — Implied odds
Pot odds adjusted for chips we *expect* to win on later streets if we hit our hand. Hand with 25% equity needs only 20% pot odds if we expect to win 3× the call when we hit. Real but easy to mis-estimate — bots usually ignore implied odds for safety.

→ B1, F3 (drawing hands).

### B5 — Stack-to-Pot Ratio (SPR)
`SPR = effective_stack / pot`. Drives postflop strategy:
- **SPR < 4** ("low-SPR"): commit-or-fold. Top pair often plays for stacks.
- **SPR 4–10**: standard play, complex decisions.
- **SPR > 10** ("deep"): implied odds matter, sets and suited connectors gain.

→ B4, F4 (postflop strategy).

### B6 — Equity realisation
Not all equity is "realisable" — out-of-position with no initiative, you may have to fold despite 35% equity. Position increases realisation; aggression increases realisation; multi-way play decreases it. Effective equity ≈ raw equity × realisation factor (~0.85 IP, ~0.75 OOP).

→ A2, B2.

---

## C. Preflop

### C1 — Preflop ranges
Set of starting hands a position should play given action so far. Tighter UTG (~15% of hands), wider BTN (~45%), even wider SB-vs-BB. Free 6-max GTO ranges from RangeConverter / GTO Wizard provide our blueprint baseline.

→ A2, C2, C3.

### C2 — Open / call / 3-bet / 4-bet / 5-bet
- **Open** — first voluntary action: raise (preferred) or call.
- **3-bet** — re-raise an opener.
- **4-bet** — re-raise a 3-bet.
- **5-bet (and beyond)** — usually all-in territory.

3-bet ranges polarise: very strong hands + bluff hands. Avoid the "merged" middle that just calls.

→ C1, C3.

### C3 — VPIP, PFR, 3-bet%
Tracking stats — see also `bot2/opponent/` and `docs/specs/2026-04-25-rewrite.md`.
- **VPIP** — voluntarily put $ in pot preflop %. Loose if >25%, nit if <18%.
- **PFR** — preflop raise %. PFR ≈ VPIP for aggressive players; PFR << VPIP for passive.
- **3-bet%** — % of facing-raise that gets re-raised.

→ E1 (archetypes).

### C4 — Position-dependent open sizes
Standard 6-max GTO opens are 2.5×BB. SB opens larger (3×) due to OOP and extra dead chips. BB squeezes wider because it's already invested 1 BB.

→ A2, C1.

### C5 — Early stack preservation
In chip-EV tournaments with weak/passive fields, avoiding early ruin can be
worth more than taking thin preflop flips. Before enough hands have passed to
build a stack and profile reads, stack-threatening preflop continues should be
restricted to literal nuts. For this bot, that means AA before hand 20; QQ/AK
and bluff 4-bets should fold to huge 4-bets or jams.

→ B3, G2.

---

## D. Postflop fundamentals

### D1 — Continuation bet (cbet)
Preflop aggressor's bet on the flop. Default frequency in 6-max GTO ≈ 60–80% on dry boards, lower on wet boards. Mechanical 100% cbet is a tell (→ AI-generated fingerprint).

→ F1, opponent-bot-distribution.md §3.1.

### D2 — Float / probe / lead
- **Float** — call a cbet planning to take it away on a later street.
- **Probe** — bet into the preflop aggressor when they checked back the flop.
- **Lead** ("donk") — out-of-position bet into the aggressor's range. Rare in GTO; often a tell when seen.

→ D1, F4.

### D3 — Check-raise
Check, then raise when opponent bets. Powerful semi-bluff or value play. **Most naive bots never check-raise** — exploit by cbetting more often than usual (D1).

→ D1, opponent-bot-distribution.md §3.1.

### D4 — Multi-barrel
Continuing aggression on multiple streets (cbet flop, bet turn, bet river). Each barrel needs increasing equity OR fold equity. Triple-barrel bluffs work especially well against bots that don't bluff-catch.

→ D1, opponent-bot-distribution.md §4.1.

### D5 — Hero call / hero fold
Call (or fold) facing aggression with a marginal hand based on opponent profile. Hero-call calling stations and AI-naive bots that overvalue thin value bets; hero-fold tight nits.

→ E1, opponent-bot-distribution.md §4.

### D6 — Thin value versus passive callers
Against opponents that call too often and rarely raise, smaller value bets can
profit with hands that would normally check back. The safe version is heads-up
only: top pair, overpair, good second pair, or equity-model advantage can bet
small; multiway river spots stay conservative because one caller is much more
likely to have us beat.

→ E1, E2, G2.

### D7 — Passive river aggression
A passive opponent's river bet is more value-heavy than a balanced player's
river bet. Marginal one-pair hands should fold more often, especially versus
large sizing. This is different from an Aggressor-style barreler, whose river
range contains more missed bluffs.

→ D5, E1, G2.

### D8 — BB defense commitment cap
Calling from the big blind versus a preflop raise creates many dominated
one-pair postflop spots. Against passive/reference fields, large flop or turn
raises are value-heavy enough that top pair, one pair, and overpairs should not
stack off after a BB defend unless equity is clearly crushing. Two-pair-plus
continues outside this cap.

→ C1, D5, G2.

---

## E. Opponent modeling

### E1 — Player archetypes
The current bot2 taxonomy is implemented through Bayesian profiles and concrete pattern detectors:
- **Nit** — VPIP <18%, plays only premium hands. Steal blinds liberally.
- **TAG** (Tight-Aggressive) — VPIP ~22%, PFR ~18%. Solid baseline. Default exploit.
- **LAG** (Loose-Aggressive) — VPIP ~28%, PFR ~25%. Wide aggressive range. Trap with strong hands; 3-bet light for value.
- **Calling Station** — VPIP >40%, AF <1. Calls everything. Don't bluff. Value-bet thin.
- **Maniac** — VPIP >40%, AF >2.5. 3-bets and barrels. Tighten preflop, hero-call medium hands.

→ C3, opponent-bot-distribution.md §3.

### E2 — Bot-origin archetypes
New axis specific to this competition (we play bots, not humans):
- **AI-generated naive** — LLM template output, mechanical, never check-raises.
- **Human-coded naive** — pot-odds + Sklansky, idiosyncratic bug patterns.
- **Hybrid** — AI scaffold + human patches on specific lines.
- **Serious** — researcher-level, plays close to GTO.

→ E1, opponent-bot-distribution.md §3.

### E3 — Aggression Factor (AF)
`(bets + raises) / calls` over postflop streets. AF >2 is aggressive, <1 is passive. Combined with VPIP forms the basic 2D archetype map.

→ E1, C3.

### E4 — Went To Showdown (WTSD)
% of flops seen that ended at showdown. High WTSD (>30%) = sticky — they don't fold postflop. Low WTSD (<20%) = folds easily on later streets, multi-barrel them.

→ D4, E1.

---

## F. Board and hand classification

### F1 — Board texture
- **Dry** — uncoordinated (e.g., K♠7♦2♣). Cbet at high frequency, rarely faces raises.
- **Wet** — connected/suited (e.g., 9♠8♠7♦). Cbet less; opponents have more equity.
- **Paired** — flop has a pair (e.g., 8♠8♦3♣). Strong cbet; few hands have it.
- **Monotone** — three of one suit. Reduce cbet, beware flush draws.

→ D1, F2.

### F2 — Hand vs range
We don't fight a single hand — we fight a probability distribution of hands the opponent can hold given the action so far. Strategy is about exploiting the *shape* of their range, not guessing their specific hand.

→ B2, C1.

### F3 — Drawing hands
Hands with significant equity from completing a draw:
- **Flush draw** — 4 same suit, ~36% to complete by river.
- **Open-ended straight draw** — 4 connected to make a straight, ~32%.
- **Gutshot** — needs one specific rank to make straight, ~17%.
- **Combo draws** (flush + straight) — can hit ~50%+.

Drawing hands have implied odds (B4) and bluff potential (D4).

→ B2, B4.

### F4 — Bucketing for blueprint
The blueprint can't store every (hole, board) pair — too many. We cluster hands into ~200 buckets per street using k-means on equity-distribution histograms with Earth Mover's Distance. Bucket index is the key into the blueprint table.

→ Spec §4.1, [Sandholm/Brown EMD paper](https://www.cs.cmu.edu/~sandholm/potential-aware_imperfect-recall.aaai14.pdf).

---

## G. Game theory

### G1 — Nash equilibrium / GTO
A strategy profile where no player can unilaterally deviate to gain. **Game-Theory-Optimal** play in poker = the equilibrium strategy. Cannot be exploited but doesn't maximally exploit weak opponents either.

→ G2, G3.

### G2 — Exploitative play
Deviating from GTO to maximally punish a specific opponent's leaks. Higher EV vs weak opponents but counter-exploitable by strong ones. Our exploit layer (Layer 2) is exactly this.

→ G1, E1, opponent-bot-distribution.md §4.

### G3 — Level-k thinking
- **Level 0** — plays randomly or by simple rule.
- **Level 1** — best-responds assuming opponent is Level 0.
- **Level 2** — best-responds assuming opponent is Level 1.
- **Level k+1** — best-responds assuming opponent is Level k.

To beat any opponent it's enough to be **one level above them**, not two. Most bots are Level 1 (best-respond to a hand-strength model). Our bracket-mode toggle is a Level-0 mask: against Level-2 opponents, *look like* Level 0 (pure GTO) so they're stuck modelling us as a weaker opponent than we are.

→ G2, opponent-bot-distribution.md §5.

### G4 — Counterfactual Regret Minimization (CFR)
Iterative algorithm that converges to Nash equilibrium in two-player zero-sum imperfect-information games. Every Annual Computer Poker Competition winner has used CFR or a derivative. We use **published pre-solved blueprints**, not run CFR ourselves at full scale.

→ G1, [pycfr](https://github.com/tansey/pycfr), [DecisionHoldem](https://github.com/AI-Decision/DecisionHoldem).

### G5 — Blueprint + real-time search (Pluribus pattern)
Pre-train a coarse blueprint policy. At decision time, do depth-limited search using the blueprint as the leaf-evaluator. Allows playing complex tree positions exactly while keeping training tractable. Our spec §7 stretch goal — only if we have CPU headroom.

→ G4, [Pluribus paper](https://www.science.org/doi/10.1126/science.aay2400).

---

## H. Tournament-specific

### H1 — Swiss format
Day 1: 3 rounds × 200 hands. Pairings by current standings. Top 32 by chip EV advance. Field is highly mixed, lots of buckets 1+2+3 (opponent-bot-distribution.md §2). Exploitative mode.

→ opponent-bot-distribution.md §2.

### H2 — Bracket of 32
Day 3: single elimination, top 32. Field is mostly buckets 4+5 (serious). Bracket-mode toggle engages — pure blueprint with cosmetic deviation. Surviving requires GTO-stable play, not exploitation.

→ G3, opponent-bot-distribution.md §5.

### H3 — Chip EV vs ICM
Chip EV maximises expected chips. ICM (Independent Chip Model) maximises expected $ given prize structure. The hackathon scores by chip EV (verified from README), so **we don't need ICM**. Future: revisit if Quadrature publishes an ICM-weighted prize.

→ B3.

---

## I. Implementation pointers

### I1 — Hand evaluation (eval7)
`eval7.evaluate([Card("As"), Card("Kh"), ...])` returns integer rank. Lower = better. Monte Carlo equity:
```python
def equity(hole, board, n_opp=1, iters=200):
    wins = 0
    for _ in range(iters):
        opp = random.sample(deck, 2)
        future_board = board + random.sample(remaining, 5 - len(board))
        if eval7.evaluate(hole + future_board) < eval7.evaluate(opp + future_board):
            wins += 1
    return wins / iters
```

→ B2, spec §6.4.

### I2 — Action log parsing
`game_state["action_log"]` is a list of dicts in chronological order. We replay it on every `decide()` call to update opponent stats. Idempotent — calling twice on the same prefix is a no-op.

→ Layer 2, spec §6.3.

### I3 — Bet sizing
`raise.amount` is **total bet in chips, not raise-by-amount**. Common errors:
- Returning `min_raise_to - current_bet` (engine treats as illegal).
- Returning `amount > your_stack` (engine may auto-fold; safer to convert to `all_in`).

Always validate via the action conversion in `bot2/decide.py` and the fallback in `bot2/safety.py`.

→ Spec §3, §6.5.

---

## Cross-graph index

```
A. Game basics ── A1 → A2 → A3 → A4
                                  └─→ F1 (board texture)
B. Math ── B1 → B2 → B3 → B4 → B5 → B6
                ↑              ↑
            (used everywhere)  (drives spec §4.1 bucketing)
C. Preflop ── C1 → C2 → C3 → C4
                          └─→ E1 (archetypes)
D. Postflop ── D1 → D2 → D3 → D4 → D5
                ↑                    └─→ E1, opp-dist §4
            (cbet — fingerprinting tell)
E. Opponent ── E1 → E2 → E3 → E4
                ↑    └─→ opp-dist
            (linked to spec Layer 2)
F. Board ── F1 → F2 → F3 → F4 (bucketing) → spec §4.1
G. Theory ── G1 ↔ G2 ↔ G3 (level-k → bracket mode) ↔ G4 ↔ G5
H. Tournament ── H1 → H2 → H3
I. Implementation ── I1 → I2 → I3 (called from spec §6)
```

If any spec section references a concept not in this KB, **add it before writing code**. The KB is the contract that prevents Codex sessions from inventing poker reasoning from training-data noise.
