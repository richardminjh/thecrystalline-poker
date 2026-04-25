# Progress Journal — Autonomous Build

Append-only log. Most recent at bottom.

## 2026-04-25 — Plan written
- IMPLEMENTATION_PLAN.md committed
- 12 tasks in TaskList
- Starting Phase 1 (engine clone)

## 2026-04-25 — Engine cloned, sandbox issues found
- `git clone https://github.com/uzlez/fullhouse-engine.git` succeeded
- Engine + bots use `eval7` for hand evaluation
- `eval7` won't build on Windows / Python 3.13 (needs MSVC build tools, no prebuilt wheel)
- Wrote `eval7` -> `treys` shim at `~/AppData/Roaming/Python/Python313/site-packages/eval7/__init__.py`
- Verified shim: royal flush, 7-card straight evaluate correctly
- Engine sandbox runner uses `signal.SIGALRM`, broken on Windows; bypassed by writing in-process arena instead

## 2026-04-25 — Bot v1 ships
- Three-layer architecture wired: blueprint (preflop ranges + postflop policy) + opponent model + exploit deviation + safety net
- Files: `bot/decide.py`, `bot/bot.py`, `bot/eval/equity.py`, `bot/blueprint/preflop.py`, `bot/blueprint/postflop.py`, `bot/opponent/{stats,tracker,exploit}.py`, `bot/params.py`
- Preflop ranges hand-encoded from 6-max GTO charts, position-aware (UTG/CO/BTN/SB/BB tiers)
- Postflop logic: equity + board-texture + SPR, cbet/bluff freq tunable via PARAMS
- Opponent model tracks VPIP/PFR/3B/AF/WTSD + bet-size concentration for AI-naive fingerprint
- Smoke-tested decide(): AKs preflop -> raise 250, 72o -> fold

## 2026-04-25 — In-process arena ships
- `harness/arena.py`: bypasses Windows-broken Docker sandbox; loads bots in-process via importlib.spec_from_file_location
- play_match() heads-up driver, round_robin() multi-bot
- Multi-seed averaging (n_seeds=3 default) to reduce variance from all-in flips

## 2026-04-25 — Initial benchmark vs reference bots (200 hands × 3 seeds each)
| Bot | Delta | W-L-D |
|---|---|---|
| The Aggressor | +150000 | 15-0-0 |
| **RexFold-v1** | **+32890** | **12-3-0** |
| ref_bot_2 | -19400 | 8-7-0 |
| The Shark | -41340 | 5-9-1 |
| The Mathematician | -44200 | 4-11-0 |
| MyBot (template) | -77950 | 0-14-1 |

- RexFold beats every reference bot except aggressor
- Aggressor wins 100% of pairings — confirms naive all-in spam is hard to counter HU short of true premium-only calling
- Critical insight for Ralph Loop: **fitness must penalise aggressor losses; exploit-layer must detect maniac fingerprint in <5 hands**
- Bug fixed mid-run: big-bet preflop guard added — fold all hands except top-8% when call costs >25% of stack and opponent unclassified
- Latency p99 well under target: avg 4ms, max 50ms (10× under the 200ms internal target, 40× under 2s sandbox)

## 2026-04-25 — Next: adversary zoo + Ralph Loop

## 2026-04-25 — Ralph Loop generation 0
- Population: 3, Frontier: 3, Best bb/100: -328.69 (worst -2000.00, win 63%)
- Champion bb/100 ever: -328.69
- Generation took 8s cumulative


## 2026-04-25 — Ralph Loop generation 0
- Population: 4, Frontier: 4, Best bb/100: +1.31 (worst -416.59, win 63%)
- Champion bb/100 ever: +1.31
- Generation took 50s cumulative


## 2026-04-25 — Ralph Loop generation 1
- Population: 4, Frontier: 3, Best bb/100: +166.10 (worst -1893.94, win 68%)
- Champion bb/100 ever: +166.10
- Generation took 84s cumulative


## 2026-04-25 — Ralph Loop generation 0
- Population: 6, Frontier: 6, Best bb/100: +200.41 (worst -76.57, win 71%)
- Champion bb/100 ever: +200.41
- Generation took 103s cumulative


## 2026-04-25 — Ralph Loop generation 0
- Population: 6, Frontier: 5, Best bb/100: +176.45 (worst -172.46, win 71%)
- Champion bb/100 ever: +176.45
- Generation took 118s cumulative


## 2026-04-25 — Ralph Loop generation 1
- Population: 6, Frontier: 6, Best bb/100: +417.72 (worst -801.94, win 63%)
- Champion bb/100 ever: +417.72
- Generation took 189s cumulative


## 2026-04-25 — Ralph Loop generation 1
- Population: 6, Frontier: 5, Best bb/100: +489.11 (worst -241.94, win 63%)
- Champion bb/100 ever: +489.11
- Generation took 205s cumulative


## 2026-04-25 — Ralph Loop generation 2
- Population: 6, Frontier: 4, Best bb/100: -230.64 (worst -1714.29, win 66%)
- Champion bb/100 ever: +417.72
- Generation took 257s cumulative


## 2026-04-25 — Ralph Loop generation 2
- Population: 6, Frontier: 3, Best bb/100: +1035.81 (worst -243.90, win 82%)
- Champion bb/100 ever: +1035.81
- Generation took 285s cumulative


## 2026-04-25 — Ralph Loop generation 3
- Population: 6, Frontier: 5, Best bb/100: -29.22 (worst -1000.00, win 66%)
- Champion bb/100 ever: +417.72
- Generation took 339s cumulative


## 2026-04-25 — Ralph Loop generation 4
- Population: 6, Frontier: 5, Best bb/100: -6.78 (worst -1851.85, win 68%)
- Champion bb/100 ever: +417.72
- Generation took 417s cumulative


## 2026-04-25 — Ralph Loop generation 3
- Population: 6, Frontier: 5, Best bb/100: +182.18 (worst -222.22, win 66%)
- Champion bb/100 ever: +1035.81
- Generation took 21987s cumulative


## 2026-04-25 — Ralph Loop generation 5
- Population: 6, Frontier: 5, Best bb/100: -145.43 (worst -1625.00, win 58%)
- Champion bb/100 ever: +417.72
- Generation took 27742s cumulative


## 2026-04-25 — Ralph Loop generation 4
- Population: 6, Frontier: 4, Best bb/100: -39.05 (worst -406.86, win 74%)
- Champion bb/100 ever: +1035.81
- Generation took 27712s cumulative


## 2026-04-25 — Ralph Loop generation 6
- Population: 6, Frontier: 6, Best bb/100: -266.79 (worst -2916.67, win 63%)
- Champion bb/100 ever: +417.72
- Generation took 27793s cumulative


## 2026-04-25 — Ralph Loop generation 5
- Population: 6, Frontier: 6, Best bb/100: +36.01 (worst -371.95, win 53%)
- Champion bb/100 ever: +1035.81
- Generation took 27779s cumulative


## 2026-04-25 — Ralph Loop generation 7
- Population: 6, Frontier: 6, Best bb/100: +557.43 (worst -433.01, win 55%)
- Champion bb/100 ever: +557.43
- Generation took 27863s cumulative


## 2026-04-25 — Ralph Loop generation 6
- Population: 6, Frontier: 3, Best bb/100: +114.66 (worst -1125.00, win 68%)
- Champion bb/100 ever: +1035.81
- Generation took 27855s cumulative


## 2026-04-25 — Ralph Loop generation 8
- Population: 6, Frontier: 4, Best bb/100: -523.01 (worst -6250.00, win 53%)
- Champion bb/100 ever: +557.43
- Generation took 27924s cumulative


## 2026-04-25 — Ralph Loop generation 7
- Population: 6, Frontier: 5, Best bb/100: -60.10 (worst -582.75, win 50%)
- Champion bb/100 ever: +1035.81
- Generation took 27924s cumulative


## 2026-04-25 — Ralph Loop generation 9
- Population: 6, Frontier: 4, Best bb/100: -129.84 (worst -1005.75, win 61%)
- Champion bb/100 ever: +557.43
- Generation took 27981s cumulative


## 2026-04-25 — Ralph Loop generation 8
- Population: 6, Frontier: 6, Best bb/100: -511.99 (worst -7500.00, win 55%)
- Champion bb/100 ever: +1035.81
- Generation took 27987s cumulative


## 2026-04-25 — Ralph Loop generation 10
- Population: 6, Frontier: 3, Best bb/100: -51.74 (worst -833.33, win 61%)
- Champion bb/100 ever: +557.43
- Generation took 28034s cumulative


## 2026-04-25 — Ralph Loop generation 11
- Population: 6, Frontier: 3, Best bb/100: -83.70 (worst -1111.11, win 63%)
- Champion bb/100 ever: +557.43
- Generation took 28080s cumulative


## 2026-04-25 — Ralph Loop generation 9
- Population: 6, Frontier: 5, Best bb/100: -39.73 (worst -375.00, win 66%)
- Champion bb/100 ever: +1035.81
- Generation took 28051s cumulative


## 2026-04-25 — Ralph Loop generation 12
- Population: 6, Frontier: 5, Best bb/100: -4.36 (worst -268.57, win 63%)
- Champion bb/100 ever: +557.43
- Generation took 28137s cumulative


## 2026-04-25 — Ralph Loop generation 10
- Population: 6, Frontier: 5, Best bb/100: -102.64 (worst -767.05, win 61%)
- Champion bb/100 ever: +1035.81
- Generation took 28109s cumulative


## 2026-04-25 — Ralph Loop generation 13
- Population: 6, Frontier: 5, Best bb/100: -99.54 (worst -700.00, win 61%)
- Champion bb/100 ever: +557.43
- Generation took 28192s cumulative


## 2026-04-25 — Ralph Loop generation 11
- Population: 6, Frontier: 6, Best bb/100: -85.05 (worst -702.61, win 63%)
- Champion bb/100 ever: +1035.81
- Generation took 28173s cumulative


## 2026-04-25 — Ralph Loop generation 14
- Population: 6, Frontier: 4, Best bb/100: +547.12 (worst -477.78, win 66%)
- Champion bb/100 ever: +557.43
- Generation took 28236s cumulative


## 2026-04-25 — Ralph Loop generation 12
- Population: 6, Frontier: 5, Best bb/100: -87.61 (worst -611.11, win 58%)
- Champion bb/100 ever: +1035.81
- Generation took 28231s cumulative


## 2026-04-25 — Ralph Loop generation 15
- Population: 6, Frontier: 3, Best bb/100: +185.48 (worst -314.94, win 71%)
- Champion bb/100 ever: +557.43
- Generation took 28289s cumulative


## 2026-04-25 — Ralph Loop generation 13
- Population: 6, Frontier: 6, Best bb/100: -350.08 (worst -4722.22, win 55%)
- Champion bb/100 ever: +1035.81
- Generation took 28289s cumulative


## 2026-04-25 — Ralph Loop generation 16
- Population: 6, Frontier: 5, Best bb/100: +197.81 (worst -274.45, win 63%)
- Champion bb/100 ever: +557.43
- Generation took 28332s cumulative


## 2026-04-25 — Ralph Loop generation 17
- Population: 6, Frontier: 4, Best bb/100: -259.34 (worst -1250.00, win 50%)
- Champion bb/100 ever: +557.43
- Generation took 28371s cumulative


## 2026-04-25 — Ralph Loop generation 14
- Population: 6, Frontier: 4, Best bb/100: -156.85 (worst -1130.95, win 32%)
- Champion bb/100 ever: +1035.81
- Generation took 28348s cumulative


## 2026-04-25 — Ralph Loop generation 18
- Population: 6, Frontier: 4, Best bb/100: -276.61 (worst -1916.67, win 71%)
- Champion bb/100 ever: +557.43
- Generation took 28419s cumulative


## 2026-04-25 — Ralph Loop generation 15
- Population: 6, Frontier: 6, Best bb/100: -1457.72 (worst -5625.00, win 63%)
- Champion bb/100 ever: +1035.81
- Generation took 28410s cumulative


## 2026-04-25 — Ralph Loop generation 19
- Population: 6, Frontier: 5, Best bb/100: -260.02 (worst -2692.31, win 61%)
- Champion bb/100 ever: +557.43
- Generation took 28471s cumulative


## 2026-04-25 — Ralph Loop generation 16
- Population: 6, Frontier: 3, Best bb/100: -68.40 (worst -555.56, win 66%)
- Champion bb/100 ever: +1035.81
- Generation took 28465s cumulative


## 2026-04-25 — Ralph Loop generation 20
- Population: 6, Frontier: 4, Best bb/100: -65.55 (worst -1833.33, win 74%)
- Champion bb/100 ever: +557.43
- Generation took 28523s cumulative


## 2026-04-25 — Ralph Loop generation 21
- Population: 6, Frontier: 4, Best bb/100: -296.41 (worst -2621.95, win 42%)
- Champion bb/100 ever: +557.43
- Generation took 28565s cumulative


## 2026-04-25 — Ralph Loop generation 17
- Population: 6, Frontier: 6, Best bb/100: -34.39 (worst -511.90, win 76%)
- Champion bb/100 ever: +1035.81
- Generation took 28530s cumulative


## 2026-04-25 — Ralph Loop generation 22
- Population: 6, Frontier: 3, Best bb/100: -1871.71 (worst -5625.00, win 53%)
- Champion bb/100 ever: +557.43
- Generation took 28600s cumulative


## 2026-04-25 — Ralph Loop generation 23
- Population: 6, Frontier: 6, Best bb/100: -240.51 (worst -2380.95, win 39%)
- Champion bb/100 ever: +557.43
- Generation took 28644s cumulative


## 2026-04-25 — Ralph Loop generation 18
- Population: 6, Frontier: 5, Best bb/100: -37.82 (worst -1025.64, win 58%)
- Champion bb/100 ever: +1035.81
- Generation took 28608s cumulative


## 2026-04-25 — Ralph Loop generation 24
- Population: 6, Frontier: 6, Best bb/100: -174.97 (worst -1269.84, win 45%)
- Champion bb/100 ever: +557.43
- Generation took 28682s cumulative


## 2026-04-25 — Ralph Loop generation 19
- Population: 6, Frontier: 3, Best bb/100: +8.29 (worst -278.51, win 68%)
- Champion bb/100 ever: +1035.81
- Generation took 28674s cumulative


## 2026-04-25 — Ralph Loop generation 25
- Population: 6, Frontier: 5, Best bb/100: -386.79 (worst -6250.00, win 58%)
- Champion bb/100 ever: +557.43
- Generation took 28730s cumulative


## 2026-04-25 — Ralph Loop generation 20
- Population: 6, Frontier: 4, Best bb/100: -558.44 (worst -7500.00, win 71%)
- Champion bb/100 ever: +1035.81
- Generation took 28729s cumulative


## 2026-04-25 — Ralph Loop generation 26
- Population: 6, Frontier: 2, Best bb/100: -60.64 (worst -1666.67, win 74%)
- Champion bb/100 ever: +557.43
- Generation took 28779s cumulative


## 2026-04-25 — Ralph Loop generation 21
- Population: 6, Frontier: 4, Best bb/100: -107.57 (worst -1805.56, win 68%)
- Champion bb/100 ever: +1035.81
- Generation took 28774s cumulative


## 2026-04-25 — Ralph Loop generation 27
- Population: 6, Frontier: 6, Best bb/100: +537.54 (worst -139.56, win 71%)
- Champion bb/100 ever: +557.43
- Generation took 28843s cumulative


## 2026-04-25 — Ralph Loop generation 22
- Population: 6, Frontier: 3, Best bb/100: -545.76 (worst -7500.00, win 63%)
- Champion bb/100 ever: +1035.81
- Generation took 28813s cumulative

