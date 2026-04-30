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

## Current Recommendation

TheCrystalline is commit-worthy for a likely non-Aggressor hackathon field. The best next diagnostics are targeted hand parsing for the two all-template bust seeds and broader robustness checks against public or hand-built archetype bots, without overfitting away from the no-Aggressor reference performance.
