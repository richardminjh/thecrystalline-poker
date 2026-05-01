# TheCrystalline Results Summary

Last updated: 2026-04-30

## Current Bot Identity

| Field | Value |
|---|---|
| Bot name | TheCrystalline |
| Active package | `bot2` |
| Engine interface | `decide(game_state: dict) -> dict` |
| Primary optimization target | 6-max fields without Aggressor-style never-fold maniacs |

## Latest 100-Seed Profile Sweeps

Each sweep used 100 seeds and 200 hands per match. `Reached SD` is measured as showdown rate among hands where TheCrystalline saw the flop, matching the harness semantics.

| Field | Seeds | Hands | Mean Delta | Median Delta | Std Dev | Min Delta | Max Delta | Wins | Win % | Busts | Bust % | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mixed no-Aggressor | 100 | 200 | +6,625 | +6,620 | 2,920 | -3,850 | +17,900 | 98/100 | 98.0% | 0/100 | 0.0% | 24.1% | 23.9% | 16.2% | 99.1% | 55.4% |
| Five Sharks | 100 | 200 | +4,938 | +5,150 | 2,972 | -8,010 | +15,850 | 96/100 | 96.0% | 0/100 | 0.0% | 23.9% | 23.2% | 0.8% | 31.1% | 21.9% |
| Five Mathematicians | 100 | 200 | +7,712 | +7,820 | 1,427 | +3,400 | +10,450 | 100/100 | 100.0% | 0/100 | 0.0% | 24.1% | 24.1% | 16.5% | 100.0% | 56.0% |
| Five Templates | 100 | 200 | +6,278 | +6,200 | 4,238 | -10,000 | +17,950 | 95/100 | 95.0% | 2/100 | 2.0% | 23.9% | 23.5% | 0.4% | 10.9% | 11.5% |
| Five ref_bot_2 | 100 | 200 | +7,712 | +7,820 | 1,427 | +3,400 | +10,450 | 100/100 | 100.0% | 0/100 | 0.0% | 24.1% | 24.1% | 16.5% | 100.0% | 56.0% |
| Standard + Aggressor | 100 | 200 | +11,104 | +11,534 | 12,435 | -10,000 | +43,144 | 82/100 | 82.0% | 14/100 | 14.0% | 21.7% | 20.9% | 18.9% | 86.1% | 56.2% |
| Five Aggressors | 100 | 200 | +18,800 | -10,000 | 30,127 | -10,000 | +50,000 | 48/100 | 48.0% | 52/100 | 52.0% | 30.9% | 22.6% | 32.3% | 57.5% | 62.0% |

## Delta Percentiles

| Field | P10 Delta | P25 Delta | P75 Delta | P90 Delta |
|---|---:|---:|---:|---:|
| Mixed no-Aggressor | +3,550 | +5,300 | +7,640 | +8,610 |
| Five Sharks | +2,650 | +3,750 | +6,425 | +7,550 |
| Five Mathematicians | +5,590 | +6,900 | +8,720 | +9,410 |
| Five Templates | +4,350 | +5,400 | +7,250 | +7,800 |
| Five ref_bot_2 | +5,590 | +6,900 | +8,720 | +9,410 |
| Standard + Aggressor | -10,000 | +4,630 | +18,420 | +24,890 |
| Five Aggressors | -10,000 | -10,000 | +50,000 | +50,000 |

## Zoo 6-Max Mixed Sweeps

Each row used 100 seeds and 200 hands per match. The mixed zoo tables exhaust the existing `harness/opp_bots` pool; the final table uses the one remaining zoo bot plus four engine reference bots to keep the table 6-max.

These rows were corrected after adding per-match tracker reset support to the in-process harness. Earlier zoo sweeps overstated some heads-up bust rates because opponent history leaked across seeds in the same Python process.

| Table | Opponents | Mean Delta | Median Delta | Std Dev | Min Delta | Max Delta | Wins | Win % | Busts | Bust % | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Zoo mixed 1 | AI v1, AI v2, AI v3, MIT-Winner, Neuron-Poker | +7,365 | +4,265 | 12,485 | -10,000 | +45,050 | 72/100 | 72.0% | 7/100 | 7.0% | 25.1% | 23.3% | 2.4% | 55.3% | 60.2% |
| Zoo mixed 2 | BuggyOvercaller, Calling-Station, Maniac, Nit, PotOdds | +31,175 | +35,517 | 17,310 | -10,000 | +50,000 | 91/100 | 91.0% | 8/100 | 8.0% | 29.6% | 28.4% | 30.5% | 90.2% | 57.7% |
| Zoo mixed 3 | Preflop-Only, Random, Sklansky, GTO-Purist, Hybrid-V1 | +6,797 | +4,272 | 12,761 | -10,000 | +45,050 | 65/100 | 65.0% | 11/100 | 11.0% | 26.6% | 23.6% | 5.1% | 41.7% | 65.8% |
| Zoo mixed 4 | Level1-Exploiter, RexSolid, DecisionHoldem-Lite, DeepStack-Lite, Pluribus-Lite | +19,855 | +18,434 | 19,409 | -10,000 | +50,000 | 80/100 | 80.0% | 14/100 | 14.0% | 27.0% | 23.7% | 8.1% | 61.8% | 58.5% |
| Zoo mixed 5 | Slumbot-Lite, Shark, Mathematician, Template, ref_bot_2 | +12,507 | +14,180 | 10,344 | -10,000 | +32,645 | 88/100 | 88.0% | 6/100 | 6.0% | 25.2% | 24.9% | 20.1% | 81.6% | 53.9% |

## Zoo Heads-Up Sweeps

Each row used 100 seeds and 200 hands against one zoo bot. Rows marked by the serious/LLM-like problem bots below use the corrected per-match reset harness numbers.

| Opponent | Mean Delta | Median Delta | Std Dev | Min Delta | Max Delta | Wins | Win % | Busts | Bust % | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AI-Archetype-1 | +4,028 | +7,602 | 6,920 | -10,000 | +10,000 | 70/100 | 70.0% | 7/100 | 7.0% | 25.6% | 24.0% | 2.5% | 50.9% | 69.5% |
| AI-Archetype-2 | +2,632 | +5,182 | 7,723 | -10,000 | +10,000 | 62/100 | 62.0% | 8/100 | 8.0% | 24.4% | 22.7% | 2.8% | 59.0% | 67.7% |
| AI-Archetype-3 | +5,954 | +6,200 | 2,743 | -5,003 | +10,000 | 95/100 | 95.0% | 0/100 | 0.0% | 24.9% | 24.5% | 0.5% | 23.0% | 20.5% |
| MIT-Winner | +5,410 | +5,375 | 2,510 | -5,050 | +10,000 | 97/100 | 97.0% | 0/100 | 0.0% | 26.1% | 25.1% | 1.1% | 54.2% | 28.3% |
| Neuron-Poker | +5,424 | +5,020 | 3,799 | -10,000 | +10,000 | 97/100 | 97.0% | 1/100 | 1.0% | 27.0% | 25.4% | 1.9% | 58.0% | 48.2% |
| BuggyOvercaller | +9,967 | +10,000 | 328 | +6,716 | +10,000 | 100/100 | 100.0% | 0/100 | 0.0% | 26.0% | 24.1% | 60.7% | 100.0% | 59.7% |
| Calling-Station | +10,000 | +10,000 | 0 | +10,000 | +10,000 | 100/100 | 100.0% | 0/100 | 0.0% | 24.8% | 24.8% | 73.8% | 100.0% | 58.3% |
| Maniac | +4,600 | +10,000 | 8,924 | -10,000 | +10,000 | 73/100 | 73.0% | 27/100 | 27.0% | 32.1% | 27.3% | 41.0% | 64.6% | 72.7% |
| Nit | +6,580 | +6,750 | 1,172 | +800 | +10,000 | 100/100 | 100.0% | 0/100 | 0.0% | 25.4% | 25.0% | 0.4% | 33.0% | 10.5% |
| PotOdds | +9,940 | +10,000 | 596 | +4,038 | +10,000 | 100/100 | 100.0% | 0/100 | 0.0% | 25.3% | 24.9% | 72.3% | 96.3% | 58.9% |
| Preflop-Only | +6,702 | +6,775 | 1,109 | +1,100 | +10,000 | 100/100 | 100.0% | 0/100 | 0.0% | 25.3% | 25.0% | 0.3% | 31.7% | 9.5% |
| Random | +7,840 | +10,000 | 4,809 | -10,000 | +10,000 | 91/100 | 91.0% | 2/100 | 2.0% | 29.4% | 25.7% | 30.0% | 28.9% | 83.0% |
| Sklansky | +6,412 | +6,625 | 1,576 | -100 | +10,000 | 99/100 | 99.0% | 0/100 | 0.0% | 25.3% | 25.0% | 0.3% | 4.0% | 5.0% |
| GTO-Purist | +3,468 | +3,623 | 4,580 | -10,000 | +10,000 | 82/100 | 82.0% | 1/100 | 1.0% | 26.2% | 25.1% | 1.3% | 44.7% | 37.7% |
| Hybrid-V1 | +2,632 | +5,182 | 7,723 | -10,000 | +10,000 | 62/100 | 62.0% | 8/100 | 8.0% | 24.4% | 22.7% | 2.8% | 59.0% | 67.7% |
| Level1-Exploiter | +6,093 | +6,425 | 2,683 | -7,173 | +10,000 | 97/100 | 97.0% | 0/100 | 0.0% | 25.1% | 24.7% | 0.4% | 20.7% | 17.0% |
| RexSolid | +5,476 | +5,400 | 2,200 | -4,900 | +10,000 | 98/100 | 98.0% | 0/100 | 0.0% | 26.3% | 25.4% | 1.1% | 47.3% | 22.2% |
| DecisionHoldem-Lite | +4,605 | +10,000 | 8,915 | -10,000 | +10,000 | 73/100 | 73.0% | 26/100 | 26.0% | 33.8% | 24.3% | 23.5% | 68.9% | 66.9% |
| DeepStack-Lite | +8,600 | +10,000 | 5,129 | -10,000 | +10,000 | 93/100 | 93.0% | 7/100 | 7.0% | 26.2% | 24.2% | 45.5% | 69.2% | 69.0% |
| Pluribus-Lite | +7,838 | +10,000 | 4,379 | -10,000 | +10,000 | 94/100 | 94.0% | 4/100 | 4.0% | 28.3% | 26.1% | 8.6% | 57.8% | 61.0% |
| Slumbot-Lite | +9,200 | +10,000 | 3,939 | -10,000 | +10,000 | 96/100 | 96.0% | 4/100 | 4.0% | 29.9% | 27.4% | 30.7% | 53.9% | 67.0% |

## External Public Bot Pool

Each row used 100 seeds and 200 hands. These opponents live under `harness/external_bots/` and are original Fullhouse adapters inspired by permissively licensed public sources; provenance and reference-only exclusions are documented in `harness/external_bots/manifest.json` and `docs/kb/external-public-opponents.md`.

| Field | Opponents | Mean Delta | Median Delta | Std Dev | Min Delta | Max Delta | Wins | Win % | Busts | Bust % | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| External HU G5-Champion-Style | G5-Champion-Style | +5,549 | +5,266 | 3,341 | -10,000 | +10,000 | 95/100 | 95.0% | 1/100 | 1.0% | 25.9% | 24.7% | 1.7% | 60.4% | 43.6% |
| External HU Slumbot-CFR-Style | Slumbot-CFR-Style | +7,425 | +7,541 | 2,246 | -2,687 | +10,000 | 99/100 | 99.0% | 0/100 | 0.0% | 24.3% | 23.9% | 7.1% | 42.6% | 48.0% |
| External HU GTOWizard-MIT-Style | GTOWizard-MIT-Style | +5,300 | +5,109 | 3,571 | -10,000 | +10,000 | 96/100 | 96.0% | 1/100 | 1.0% | 26.5% | 25.2% | 1.8% | 72.3% | 48.9% |
| External champion pool | Shark, G5-Champion-Style, Slumbot-CFR-Style, GTOWizard-MIT-Style, Pluribus-Lite | +9,542 | +7,508 | 10,558 | -10,000 | +42,600 | 86/100 | 86.0% | 3/100 | 3.0% | 23.5% | 19.9% | 5.3% | 63.6% | 45.0% |

## High-Fidelity Opponent Track

Unless marked as a smoke row, each row used 100 seeds and 200 hands. These opponents live under `harness/high_fidelity_bots/` and carry explicit fidelity labels. `partial-port` means key strategy ideas were ported but the original source/runtime is not running; `solver-blueprint` means an embedded abstract strategy table, not full no-limit GTO.

Source-faithful G5 is now available as a local-only training opponent under `harness/high_fidelity_bots/source_faithful/g5/`. It has passed protocol and tournament-runner smoke matches, but it has not yet been run through the full 100-seed x 200-hand table below.

| Field | Opponents | Fidelity | Mean Delta | Median Delta | Std Dev | Min Delta | Max Delta | Wins | Win % | Busts | Bust % | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HF HU G5 partial-port | G5-Partial-Port | partial-port | +3,850 | +4,366 | 5,616 | -10,000 | +10,000 | 79/100 | 79.0% | 4/100 | 4.0% | 26.7% | 24.9% | 2.1% | 63.1% | 59.7% |
| HF HU Slumbot partial-port | Slumbot-Partial-Port | partial-port | +3,447 | +6,858 | 7,675 | -10,000 | +10,000 | 71/100 | 71.0% | 15/100 | 15.0% | 24.2% | 23.8% | 9.2% | 48.8% | 68.4% |
| HF HU abstract CFR blueprint | Abstract-CFR-Blueprint | solver-blueprint | +2,636 | +7,696 | 8,568 | -10,000 | +10,000 | 66/100 | 66.0% | 26/100 | 26.0% | 26.5% | 25.9% | 15.8% | 48.9% | 65.9% |
| High-fidelity mixed pool | Shark, G5-Partial-Port, Slumbot-Partial-Port, Abstract-CFR-Blueprint, Pluribus-Lite | mixed | +6,935 | +5,465 | 13,916 | -10,000 | +45,080 | 62/100 | 62.0% | 21/100 | 21.0% | 24.6% | 21.6% | 7.1% | 51.9% | 55.3% |

## Zoo Opponent Behavior Glossary

| Bot | Behavior summary |
|---|---|
| AI-Archetype-1 | Mechanical LLM-style bot that estimates crude strength and uses distinctive large postflop pot-fraction bets. It tends to c-bet predictably and does not represent deep multi-street reasoning. |
| AI-Archetype-2 | Another LLM-style bot that bets about two-thirds pot very frequently and has brittle preflop raise-count logic. It folds too much to perceived 3-bet pressure but can still create awkward medium-large pots. |
| AI-Archetype-3 | Crude equity-maximizer with polarized sizing: small bets for medium strength and pot-sized bets for high estimated equity. It is more disciplined than v1/v2 and less prone to obvious spew. |
| MIT-Winner | Tight-aggressive community/winner archetype using Monte Carlo equity, position-ish opening, and polarized value/bluff sizing. It is meant to resemble a competent public MIT Pokerbots-style submission. |
| Neuron-Poker | Community-tier serious bot using heuristic ranges and Monte Carlo equity with looser postflop calls. It behaves like a TAG bot that can become sticky when equity estimates justify continuing. |
| BuggyOvercaller | Human-coded mistake bot that raises obvious preflop strength but overcalls any postflop price below half pot. It is highly exploitable by value betting and poor at folding marginal hands. |
| Calling-Station | Extreme passive caller that checks when possible and calls whenever facing a bet. It is almost never bluffable, but it pays off strong and thin value relentlessly. |
| Maniac | Aggressive random-pressure bot that raises often and barrels across streets. It is not as deterministic as engine Aggressor, but it creates high-variance stack-off spots. |
| Nit | Very tight bot that plays only top starting hands and rarely fights postflop without initiative. It overfolds blinds and postflop aggression, making it vulnerable to steals. |
| PotOdds | Naive pot-odds calculator with crude equity estimates against random hands. It calls whenever estimated equity beats price, so it can be value-owned but may not fold enough to bluffs. |
| Preflop-Only | Tight preflop bot that largely gives up after the flop. It tests whether TheCrystalline steals enough and avoids paying off the rare strong preflop range. |
| Random | Uniformly random legal-action bot. It exposes safety and variance handling more than poker skill because its nonsensical actions can create unusual pot geometry. |
| Sklansky | Human-coded hand-group bot using simple Sklansky-style preflop groups and predictable postflop c-bets. It is tight enough to avoid total collapse but easy to pressure after its range caps. |
| GTO-Purist | Serious-ish balanced bot with tight ranges, randomized c-bets, and no opponent modeling. It is less exploitable than passive bots and tests whether TheCrystalline can win without obvious leaks to attack. |
| Hybrid-V1 | AI-Archetype-2 with a human patch to stop folding premiums to 3-bets. It retains mechanical betting patterns but is harder to punish preflop than the pure LLM-style version. |
| Level1-Exploiter | Tight value-oriented bot that assumes opponents are roughly GTO, overfolds marginal hands, and value-bets thinly. It tests river discipline and whether TheCrystalline can exploit overfolding. |
| RexSolid | Cautious solid/exploit hybrid with Monte Carlo equity, conservative deviations, and hard risk control. It is designed to avoid self-destruction and resembles a careful competitor submission. |
| DecisionHoldem-Lite | Safe depth-limited solving analogue that evaluates multiple opponent ranges and chooses robust actions. The original 50/50 heads-up result was a harness contamination artifact; corrected diagnostics still show high variance but a profitable 73% win rate. |
| DeepStack-Lite | Continual re-solving analogue that recomputes equity and EV at every decision against heuristic ranges. It creates stack-pressure spots, but corrected heads-up diagnostics are positive with a much lower 7% bust rate. |
| Pluribus-Lite | Blueprint-range bot with real-time refinement and strong anti-aggression guards. It is generally solid, handles all-ins tightly, and is a good proxy for stronger public submissions. |
| Slumbot-Lite | Action-abstraction bot using discrete bet sizes and hand-tuned solver-like policies. It creates pressure with varied sizing and exposed some high-variance heads-up outcomes. |

## Earlier No-Aggressor Diagnostic

This was the initial 50-seed 6-max no-Aggressor diagnostic with a copied Shark replacing Aggressor.

| Metric | Result |
|---|---:|
| Mean delta | +3,933 |
| Median delta | +3,913 |
| Win rate | 96% |
| Bust rate | 0% |
| Worst seed | -8,770 |
| Std dev | 3,769 |

## Interpretation

| Area | Read |
|---|---|
| No-Aggressor mixed field | Healthy. Strong positive mean and median, 98% win rate, and 0% busts across 100 seeds. |
| Passive reference bots | Very healthy. Mathematician and ref_bot_2 sweeps are 100% wins with low variance. |
| Tight reference bots | Positive but lower edge. Five Sharks remains profitable with 96% wins and 0% busts. |
| Template-only field | Profitable but has a small bust mode: 2 busts in 100 seeds. |
| Aggressor fields | High variance. The bot can win large, but Aggressor-heavy fields produce unacceptable bust rates if that archetype is common. |
| Zoo mixed fields | Positive but still swingy. Corrected mixed zoo 3/4 results improved to +6,797 and +19,855 mean delta, but retain 11-14% bust rates. |
| Zoo heads-up fields | Strong against passive/simple bots and most solver-lite bots after reset correction. Maniac remains the clearest high-variance heads-up risk; DecisionHoldem-Lite is no longer a 50/50 coin flip. |
| Rejected strategy caps | Postflop escalation caps, river stack-off caps, anti-maniac raise downgrades, and HU short-stack tightening were tested but made the targeted diagnostics worse, so they were not kept. |

## Current Recommendation

TheCrystalline is commit-worthy for a likely non-Aggressor reference field. The best next improvement should be based on deeper hand-cluster analysis rather than blunt commitment caps, because the obvious variance-control overlays hurt the targeted zoo diagnostics despite preserving the no-Aggressor baseline.
