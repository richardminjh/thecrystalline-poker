# TheCrystalline Results Report

Last updated: 2026-05-01

## Executive Summary

TheCrystalline (`bot2`) is currently strongest in normal 6-max fields and in
heads-up tests against structured opponents. The clearest new finding is that
TheCrystalline shows a positive edge against the local Fullhouse-adapted,
source-faithful G5 runtime:

| Finding | Result |
|---|---:|
| Heads-up vs G5-Source-Faithful | +2,491.5 mean chips over 100 seeds x 200 hands |
| Match win rate vs G5-Source-Faithful | 88/100 |
| Bust rate vs G5-Source-Faithful | 0/100 |

Interpret this precisely: this is an edge over the Fullhouse version of G5,
where the original public G5 C# decision layer, native C++ decision library,
opponent-model data, and preflop charts are driven through our Fullhouse
adapter. It is not a claim that TheCrystalline beat G5 in the original ACPC
environment.

## Bot Identity

| Field | Value |
|---|---|
| Bot name | TheCrystalline |
| Active package | `bot2` |
| Interface | `decide(game_state: dict) -> dict` |
| Submission artifact | `submission/bot.py`, built from `bot2` |
| Primary target | 6-max Fullhouse fields without pure maniac dominance |

## Methodology

Unless stated otherwise, each benchmark uses 100 seeds and 200 hands per seed.
Chip delta is measured from TheCrystalline's starting stack. `Reached SD` is
showdown rate among hands where TheCrystalline saw the flop.

The G5 source-faithful sweep was run as one fresh process per seed because the
.NET/native G5 runtime terminated a long in-process sweep without a Python
traceback. The per-seed isolation keeps the same game seeds and tournament
metrics while avoiding native runtime accumulation.

## High-Fidelity Opponents

These are the most meaningful public-bot benchmarks. They live under
`harness/high_fidelity_bots/` and carry explicit fidelity labels.

| Field | Opponent(s) | Fidelity | Mean Delta | Median | Std Dev | Min | Max | Wins | Busts | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HU G5 source-faithful | G5-Source-Faithful | source-faithful | +2,492 | +2,325 | 2,071 | -4,100 | +7,450 | 88/100 | 0/100 | 29.4% | 24.4% | 15.2% | 37.5% | 41.6% |
| HU G5 partial-port | G5-Partial-Port | partial-port | +3,850 | +4,366 | 5,616 | -10,000 | +10,000 | 79/100 | 4/100 | 26.7% | 24.9% | 2.1% | 63.1% | 59.7% |
| HU Slumbot partial-port | Slumbot-Partial-Port | partial-port | +3,447 | +6,858 | 7,675 | -10,000 | +10,000 | 71/100 | 15/100 | 24.2% | 23.8% | 9.2% | 48.8% | 68.4% |
| HU abstract CFR blueprint | Abstract-CFR-Blueprint | solver-blueprint | +2,636 | +7,696 | 8,568 | -10,000 | +10,000 | 66/100 | 26/100 | 26.5% | 25.9% | 15.8% | 48.9% | 65.9% |
| 6-max high-fidelity mixed | Shark, G5-Partial-Port, Slumbot-Partial-Port, Abstract-CFR-Blueprint, Pluribus-Lite | mixed | +6,935 | +5,465 | 13,916 | -10,000 | +45,080 | 62/100 | 21/100 | 24.6% | 21.6% | 7.1% | 51.9% | 55.3% |

## Core 6-Max Profile Sweeps

These are the main health checks against engine reference fields and known risk
profiles.

| Field | Mean Delta | Median | Std Dev | Min | Max | Wins | Busts | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Mixed no-Aggressor | +6,625 | +6,620 | 2,920 | -3,850 | +17,900 | 98/100 | 0/100 | 24.1% | 23.9% | 16.2% | 99.1% | 55.4% |
| Five Sharks | +4,938 | +5,150 | 2,972 | -8,010 | +15,850 | 96/100 | 0/100 | 23.9% | 23.2% | 0.8% | 31.1% | 21.9% |
| Five Mathematicians | +7,712 | +7,820 | 1,427 | +3,400 | +10,450 | 100/100 | 0/100 | 24.1% | 24.1% | 16.5% | 100.0% | 56.0% |
| Five Templates | +6,278 | +6,200 | 4,238 | -10,000 | +17,950 | 95/100 | 2/100 | 23.9% | 23.5% | 0.4% | 10.9% | 11.5% |
| Five ref_bot_2 | +7,712 | +7,820 | 1,427 | +3,400 | +10,450 | 100/100 | 0/100 | 24.1% | 24.1% | 16.5% | 100.0% | 56.0% |
| Standard + Aggressor | +11,104 | +11,534 | 12,435 | -10,000 | +43,144 | 82/100 | 14/100 | 21.7% | 20.9% | 18.9% | 86.1% | 56.2% |
| Five Aggressors | +18,800 | -10,000 | 30,127 | -10,000 | +50,000 | 48/100 | 52/100 | 30.9% | 22.6% | 32.3% | 57.5% | 62.0% |

### Delta Percentiles

| Field | P10 | P25 | P75 | P90 |
|---|---:|---:|---:|---:|
| Mixed no-Aggressor | +3,550 | +5,300 | +7,640 | +8,610 |
| Five Sharks | +2,650 | +3,750 | +6,425 | +7,550 |
| Five Mathematicians | +5,590 | +6,900 | +8,720 | +9,410 |
| Five Templates | +4,350 | +5,400 | +7,250 | +7,800 |
| Five ref_bot_2 | +5,590 | +6,900 | +8,720 | +9,410 |
| Standard + Aggressor | -10,000 | +4,630 | +18,420 | +24,890 |
| Five Aggressors | -10,000 | -10,000 | +50,000 | +50,000 |

## External Public Bot Pool

These are lightweight public-source-inspired Fullhouse adapters. They are useful
for coverage, but they are not source-faithful champion bots.

| Field | Opponent(s) | Mean Delta | Median | Std Dev | Min | Max | Wins | Busts | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| HU G5-Champion-Style | G5-Champion-Style | +5,549 | +5,266 | 3,341 | -10,000 | +10,000 | 95/100 | 1/100 | 25.9% | 24.7% | 1.7% | 60.4% | 43.6% |
| HU Slumbot-CFR-Style | Slumbot-CFR-Style | +7,425 | +7,541 | 2,246 | -2,687 | +10,000 | 99/100 | 0/100 | 24.3% | 23.9% | 7.1% | 42.6% | 48.0% |
| HU GTOWizard-MIT-Style | GTOWizard-MIT-Style | +5,300 | +5,109 | 3,571 | -10,000 | +10,000 | 96/100 | 1/100 | 26.5% | 25.2% | 1.8% | 72.3% | 48.9% |
| Champion-style 6-max pool | Shark, G5-Champion-Style, Slumbot-CFR-Style, GTOWizard-MIT-Style, Pluribus-Lite | +9,542 | +7,508 | 10,558 | -10,000 | +42,600 | 86/100 | 3/100 | 23.5% | 19.9% | 5.3% | 63.6% | 45.0% |

## Zoo Sweeps

The zoo is broad and intentionally uneven. It exposes variance and exploit
holes, but it should not be read as a champion-bot result.

### Mixed 6-Max Zoo

| Table | Opponents | Mean Delta | Median | Std Dev | Min | Max | Wins | Busts | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Zoo mixed 1 | AI v1, AI v2, AI v3, MIT-Winner, Neuron-Poker | +7,365 | +4,265 | 12,485 | -10,000 | +45,050 | 72/100 | 7/100 | 25.1% | 23.3% | 2.4% | 55.3% | 60.2% |
| Zoo mixed 2 | BuggyOvercaller, Calling-Station, Maniac, Nit, PotOdds | +31,175 | +35,517 | 17,310 | -10,000 | +50,000 | 91/100 | 8/100 | 29.6% | 28.4% | 30.5% | 90.2% | 57.7% |
| Zoo mixed 3 | Preflop-Only, Random, Sklansky, GTO-Purist, Hybrid-V1 | +6,797 | +4,272 | 12,761 | -10,000 | +45,050 | 65/100 | 11/100 | 26.6% | 23.6% | 5.1% | 41.7% | 65.8% |
| Zoo mixed 4 | Level1-Exploiter, SteadySolid, DecisionHoldem-Lite, DeepStack-Lite, Pluribus-Lite | +19,855 | +18,434 | 19,409 | -10,000 | +50,000 | 80/100 | 14/100 | 27.0% | 23.7% | 8.1% | 61.8% | 58.5% |
| Zoo mixed 5 | Slumbot-Lite, Shark, Mathematician, Template, ref_bot_2 | +12,507 | +14,180 | 10,344 | -10,000 | +32,645 | 88/100 | 6/100 | 25.2% | 24.9% | 20.1% | 81.6% | 53.9% |

### Heads-Up Zoo

| Opponent | Mean Delta | Median | Std Dev | Min | Max | Wins | Busts | VPIP | PFR | Saw Flop | Reached SD | Won at SD |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| AI-Archetype-1 | +4,028 | +7,602 | 6,920 | -10,000 | +10,000 | 70/100 | 7/100 | 25.6% | 24.0% | 2.5% | 50.9% | 69.5% |
| AI-Archetype-2 | +2,632 | +5,182 | 7,723 | -10,000 | +10,000 | 62/100 | 8/100 | 24.4% | 22.7% | 2.8% | 59.0% | 67.7% |
| AI-Archetype-3 | +5,954 | +6,200 | 2,743 | -5,003 | +10,000 | 95/100 | 0/100 | 24.9% | 24.5% | 0.5% | 23.0% | 20.5% |
| MIT-Winner | +5,410 | +5,375 | 2,510 | -5,050 | +10,000 | 97/100 | 0/100 | 26.1% | 25.1% | 1.1% | 54.2% | 28.3% |
| Neuron-Poker | +5,424 | +5,020 | 3,799 | -10,000 | +10,000 | 97/100 | 1/100 | 27.0% | 25.4% | 1.9% | 58.0% | 48.2% |
| BuggyOvercaller | +9,967 | +10,000 | 328 | +6,716 | +10,000 | 100/100 | 0/100 | 26.0% | 24.1% | 60.7% | 100.0% | 59.7% |
| Calling-Station | +10,000 | +10,000 | 0 | +10,000 | +10,000 | 100/100 | 0/100 | 24.8% | 24.8% | 73.8% | 100.0% | 58.3% |
| Maniac | +4,600 | +10,000 | 8,924 | -10,000 | +10,000 | 73/100 | 27/100 | 32.1% | 27.3% | 41.0% | 64.6% | 72.7% |
| Nit | +6,580 | +6,750 | 1,172 | +800 | +10,000 | 100/100 | 0/100 | 25.4% | 25.0% | 0.4% | 33.0% | 10.5% |
| PotOdds | +9,940 | +10,000 | 596 | +4,038 | +10,000 | 100/100 | 0/100 | 25.3% | 24.9% | 72.3% | 96.3% | 58.9% |
| Preflop-Only | +6,702 | +6,775 | 1,109 | +1,100 | +10,000 | 100/100 | 0/100 | 25.3% | 25.0% | 0.3% | 31.7% | 9.5% |
| Random | +7,840 | +10,000 | 4,809 | -10,000 | +10,000 | 91/100 | 2/100 | 29.4% | 25.7% | 30.0% | 28.9% | 83.0% |
| Sklansky | +6,412 | +6,625 | 1,576 | -100 | +10,000 | 99/100 | 0/100 | 25.3% | 25.0% | 0.3% | 4.0% | 5.0% |
| GTO-Purist | +3,468 | +3,623 | 4,580 | -10,000 | +10,000 | 82/100 | 1/100 | 26.2% | 25.1% | 1.3% | 44.7% | 37.7% |
| Hybrid-V1 | +2,632 | +5,182 | 7,723 | -10,000 | +10,000 | 62/100 | 8/100 | 24.4% | 22.7% | 2.8% | 59.0% | 67.7% |
| Level1-Exploiter | +6,093 | +6,425 | 2,683 | -7,173 | +10,000 | 97/100 | 0/100 | 25.1% | 24.7% | 0.4% | 20.7% | 17.0% |
| SteadySolid | +5,476 | +5,400 | 2,200 | -4,900 | +10,000 | 98/100 | 0/100 | 26.3% | 25.4% | 1.1% | 47.3% | 22.2% |
| DecisionHoldem-Lite | +4,605 | +10,000 | 8,915 | -10,000 | +10,000 | 73/100 | 26/100 | 33.8% | 24.3% | 23.5% | 68.9% | 66.9% |
| DeepStack-Lite | +8,600 | +10,000 | 5,129 | -10,000 | +10,000 | 93/100 | 7/100 | 26.2% | 24.2% | 45.5% | 69.2% | 69.0% |
| Pluribus-Lite | +7,838 | +10,000 | 4,379 | -10,000 | +10,000 | 94/100 | 4/100 | 28.3% | 26.1% | 8.6% | 57.8% | 61.0% |
| Slumbot-Lite | +9,200 | +10,000 | 3,939 | -10,000 | +10,000 | 96/100 | 4/100 | 29.9% | 27.4% | 30.7% | 53.9% | 67.0% |

## Interpretation

| Area | Read |
|---|---|
| Source-faithful G5 | Strong positive result. TheCrystalline appears to have a real edge over the Fullhouse-adapted G5 runtime, with no busts and 88% match wins. Do not generalize this to original ACPC G5 without an ACPC-native replay. |
| Normal 6-max fields | Healthy. Mixed no-Aggressor remains the cleanest target profile: +6,625 mean delta, 98% wins, 0% busts. |
| Passive/reference fields | Very healthy. Mathematician and ref_bot_2 profiles are 100% wins with low variance. |
| Tight reference fields | Positive but lower edge. Five Sharks is profitable with 96% wins and no busts. |
| Aggressor-heavy fields | High variance and still the main risk. Five Aggressors has huge upside but a 52% bust rate. |
| Partial-port / solver-blueprint bots | Positive but less consistent than the lightweight zoo. These are useful stress tests, not proof against original champion environments. |
| Zoo fields | Broadly profitable but noisy. Use the zoo as regression coverage and exploit discovery, not as the primary readiness signal. |

## Recommendation

TheCrystalline is currently strong enough to keep the main strategy direction.
The best next work is not a broad rewrite; it is targeted analysis of the
remaining bad clusters: Aggressor-heavy busts, high-variance heads-up losses,
and spots where strong adapted opponents drag the bot into thin showdown losses.
