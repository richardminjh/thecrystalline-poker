# Manual Hand Audit - TheCrystalline

Generated: 2026-05-01

This report is for manual review only. It does not recommend a strategy patch by itself. The intended use is to look for repeated, narrow, obvious mistakes before touching `bot2`.

## Review Policy

- Do not patch from a single bad beat or one-off cooler.
- Only consider a strategy change if the same decision pattern appears across multiple hands and survives the full regression suite.
- Treat Five-Aggressor hands as a pathological variance stress test, not as the primary hackathon-readiness signal.

## Reproducibility Notes

- G5 replay deltas may not exactly match the earlier 100-seed aggregate because the source-faithful G5 runtime samples some decisions internally. The seed list still targets the prior non-winning/tie seeds, but the replayed hand outcomes are for manual pattern review rather than exact aggregate reproduction.
- The Five-Aggressor section is a fresh current replay, not a copy of the historical results table. It found 38 busts in this audit run; the important read is still the same: the field is an artificial no-fold variance stress case.

## G5 Source-Faithful Non-Winning Seeds

Seeds reviewed: `242, 1042, 3142, 3842, 4042, 4542, 4642, 4842, 5342, 7242, 7342, 8442`. This includes tie seed `3842` in addition to losing seeds.

### G5 seed 242: match delta `-1,400`

#### Hand 37 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,950` -> `10,050`
- Hole: `['3c', 'Ac']` (`A3s`)
- Final board: `['Ts', '2d', '3s', 'Kh', '7c']`
- Pot: `1,800`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +1800
- Commentary: **Medium loss; review for repeated pattern before considering any patch.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | call | 600 | |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 131 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,050` -> `10,750`
- Hole: `['3d', '5d']` (`53s`)
- Final board: `['Ts', '7h', 'Qs', 'Qc', 'Ks']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 10 (worst #3)

- Delta: `-250` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `10,600` -> `10,350`
- Hole: `['8d', 'Ks']` (`K8o`)
- Final board: `[]`
- Pot: `1,150`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `250` chips; biggest subject amount field: `250`
- Winner(s): G5-Source-Faithful +1150
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 900 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

### G5 seed 1042: match delta `-250`

#### Hand 41 (worst #1)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,800` -> `9,500`
- Hole: `['Qh', '6h']` (`Q6s`)
- Final board: `['2c', 'Th', 'Jd', 'Js', '8d']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 141 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,200` -> `8,900`
- Hole: `['6c', 'Qc']` (`Q6s`)
- Final board: `['Jd', '2h', '8s', 'Td', '6s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 165 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,150` -> `9,850`
- Hole: `['9s', '7s']` (`97s`)
- Final board: `['4c', 'Tc', 'Ts', 'Ah', '6s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 3142: match delta `+250`

#### Hand 41 (worst #1)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,700` -> `10,400`
- Hole: `['6s', '6h']` (`66`)
- Final board: `['Td', '4d', 'Kd', '3d', '4s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 129 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,550` -> `10,250`
- Hole: `['Jc', 'Kc']` (`KJs`)
- Final board: `['Ts', 'Ad', '6s', '5c', '7s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 179 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,000` -> `10,700`
- Hole: `['Kc', 'Td']` (`KTo`)
- Final board: `['7c', '2c', '3h', 'Qs', '8s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 3842: match delta `+2,000`

#### Hand 23 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,550` -> `9,650`
- Hole: `['Jd', 'Jc']` (`JJ`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 85 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,500` -> `9,200`
- Hole: `['9s', '9h']` (`99`)
- Final board: `['Kd', 'Qd', 'Qc', 'Th', '4h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 127 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,850` -> `9,550`
- Hole: `['Kh', '7h']` (`K7s`)
- Final board: `['4d', '5d', 'Ah', '9s', '2h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 4042: match delta `+550`

#### Hand 131 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `12,300` -> `11,400`
- Hole: `['Ac', '4c']` (`A4s`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 155 (worst #2)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,550` -> `10,650`
- Hole: `['2s', 'As']` (`A2s`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 33 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,750` -> `10,450`
- Hole: `['Js', 'Td']` (`JTo`)
- Final board: `['5h', '7h', '7c', '9d', '3s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 4542: match delta `-1,800`

#### Hand 107 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,400` -> `9,500`
- Hole: `['3s', 'As']` (`A3s`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 121 (worst #2)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,700` -> `8,800`
- Hole: `['Jd', 'Jc']` (`JJ`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 139 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `8,650` -> `8,350`
- Hole: `['Ad', '8h']` (`A8o`)
- Final board: `['7d', 'Qs', '6h', '9s', '7h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 4642: match delta `-2,900`

#### Hand 7 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,550` -> `9,650`
- Hole: `['3s', 'As']` (`A3s`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 39 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,500` -> `10,200`
- Hole: `['Ad', '8h']` (`A8o`)
- Final board: `['7d', 'Qs', '6h', '9s', '7h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 69 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,700` -> `9,400`
- Hole: `['6h', '4h']` (`64s`)
- Final board: `['9s', '5s', 'As', '5d', 'Jh']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 4842: match delta `-1,950`

#### Hand 100 (worst #1)

- Delta: `-900` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `10,450` -> `9,550`
- Hole: `['Ah', 'Kd']` (`AKo`)
- Final board: `['4d', '7h', '7c', 'Tc', '2c']`
- Pot: `1,800`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `900` chips; biggest subject amount field: `650`
- Winner(s): G5-Source-Faithful +1800
- Commentary: **Medium loss; review for repeated pattern before considering any patch.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 900 | |
| preflop | 0 | call | 650 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| flop | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |

#### Hand 13 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,800` -> `9,500`
- Hole: `['7h', 'Kh']` (`K7s`)
- Final board: `['8c', '4c', '9c', '6s', '4s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 51 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,550` -> `9,250`
- Hole: `['Th', 'Qd']` (`QTo`)
- Final board: `['3s', '7c', '8h', '2c', 'Jc']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 5342: match delta `+2,450`

#### Hand 51 (worst #1)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,950` -> `11,650`
- Hole: `['Qh', '7h']` (`Q7s`)
- Final board: `['Tc', '6c', '9d', '5s', '4c']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 105 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,450` -> `11,150`
- Hole: `['Kh', '6h']` (`K6s`)
- Final board: `['9h', '7c', '3s', '7h', 'Ac']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 153 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,000` -> `10,700`
- Hole: `['Jh', 'Kh']` (`KJs`)
- Final board: `['2s', '2c', '7c', '3s', '6d']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 7242: match delta `-400`

#### Hand 127 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,250` -> `9,350`
- Hole: `['5d', 'Ad']` (`A5s`)
- Final board: `['6s', 'Qc', 'Jh', 'Qh', '8h']`
- Pot: `1,800`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +1800
- Commentary: **Medium loss; review for repeated pattern before considering any patch.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | call | 600 | |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 49 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,750` -> `9,450`
- Hole: `['6s', '9s']` (`96s`)
- Final board: `['Td', 'Jc', '4s', 'Qc', 'Jh']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 105 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,850` -> `10,550`
- Hole: `['7d', 'Ad']` (`A7s`)
- Final board: `['Qc', '5c', '3s', '9s', '2c']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 7342: match delta `-150`

#### Hand 27 (worst #1)

- Delta: `-900` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,600` -> `8,700`
- Hole: `['5d', 'Ad']` (`A5s`)
- Final board: `[]`
- Pot: `3,850`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `900` chips; biggest subject amount field: `900`
- Winner(s): G5-Source-Faithful +3850
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | raise | 900 | <- TheCrystalline |
| preflop | 1 | raise | 2950 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 79 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `8,400` -> `8,100`
- Hole: `['Ad', '8c']` (`A8o`)
- Final board: `['Ts', 'Kc', '6h', '9h', '6d']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 97 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `8,200` -> `7,900`
- Hole: `['2h', 'Kh']` (`K2s`)
- Final board: `['6h', '4d', '3d', '9c', '3h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

### G5 seed 8442: match delta `+400`

#### Hand 33 (worst #1)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,050` -> `9,750`
- Hole: `['Ac', '6c']` (`A6s`)
- Final board: `['Qh', 'Kd', '7h', 'Qs', '2c']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 69 (worst #2)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,400` -> `10,100`
- Hole: `['Qc', 'Ts']` (`QTo`)
- Final board: `['Kd', '5h', '3s', '7d', '7s']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

#### Hand 71 (worst #3)

- Delta: `-300` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `10,050` -> `9,750`
- Hole: `['3c', '3h']` (`33`)
- Final board: `['Td', '4h', '8h', '9s', '5h']`
- Pot: `600`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `200` chips; biggest subject amount field: `200`
- Winner(s): G5-Source-Faithful +600
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 300 | |
| preflop | 0 | call | 200 | <- TheCrystalline |
| flop | 0 | check | 0 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| turn | 0 | check | 0 | <- TheCrystalline |
| turn | 1 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |
| river | 1 | check | 0 | |

## Worst No-Aggressor Seeds

Worst five seeds by match delta in the copied-Shark no-Aggressor field:

| Seed | Match Delta | Final Stack |
|---:|---:|---:|
| 8342 | -10,000 | 0 |
| 3942 | -5,350 | 4,650 |
| 8242 | -3,600 | 6,400 |
| 4042 | -2,500 | 7,500 |
| 9342 | +958 | 10,958 |

### No-Aggressor seed 8342: match delta `-10,000`

#### Hand 29 (worst #1)

- Delta: `-9,650` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,650` -> `1,000`
- Hole: `['Ah', 'As']` (`AA`)
- Final board: `['Jh', '8c', '4h', 'Tc', '9c']`
- Pot: `20,300`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `10,650` chips; biggest subject amount field: `10,650`
- Winner(s): The Shark +19300, TheCrystalline +1000
- Commentary: **Premium-stack or strong-value commitment; review sizing, but do not assume leak from result alone.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 1200 | |
| preflop | 0 | raise | 2760 | <- TheCrystalline |
| preflop | 1 | all_in | 9650 | |
| preflop | 0 | all_in | 10650 | <- TheCrystalline |

#### Hand 84 (worst #2)

- Delta: `-1,450` chips
- Position/players: `BTN`, 6-handed, seat `0`
- Stack: `1,450` -> `0`
- Hole: `['Qd', 'As']` (`AQo`)
- Final board: `['Ks', 'Tc', '4h', '3s', '8d']`
- Pot: `12,750`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `1,450` chips; biggest subject amount field: `1,450`
- Winner(s): The Shark_2 +200, The Shark_2 +150, The Shark_2 +2700, The Shark_2 +9700
- Commentary: **Medium loss; review for repeated pattern before considering any patch.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 2 | big_blind | 100 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | all_in | 1450 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 5 | raise | 6900 | |
| preflop | 5 | check | 0 | |
| preflop | 5 | all_in | 4250 | |

#### Hand 5 (worst #3)

- Delta: `-50` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,050` -> `10,000`
- Hole: `['3c', '8s']` (`83o`)
- Final board: `[]`
- Pot: `150`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +150
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 17 (worst #4)

- Delta: `-50` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,500` -> `10,450`
- Hole: `['4h', '8c']` (`84o`)
- Final board: `[]`
- Pot: `750`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark_2 +750
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |

### No-Aggressor seed 3942: match delta `-5,350`

#### Hand 138 (worst #1)

- Delta: `-11,350` chips
- Position/players: `BTN`, 6-handed, seat `0`
- Stack: `14,050` -> `2,700`
- Hole: `['Kc', 'Kd']` (`KK`)
- Final board: `['3s', 'Jd', 'Td', '2s', '3h']`
- Pot: `25,550`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `14,050` chips; biggest subject amount field: `14,050`
- Winner(s): The Shark_2 +200, The Shark_2 +150, The Shark_2 +22500, TheCrystalline +2700
- Commentary: **Premium-stack or strong-value commitment; review sizing, but do not assume leak from result alone.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 2 | big_blind | 100 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | raise | 1800 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 5 | raise | 9000 | |
| preflop | 0 | all_in | 14050 | <- TheCrystalline |
| preflop | 5 | all_in | 2350 | |

#### Hand 10 (worst #2)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `10,150` -> `10,050`
- Hole: `['9s', '7d']` (`97o`)
- Final board: `[]`
- Pot: `750`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +750
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 600 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 82 (worst #3)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `11,950` -> `11,850`
- Hole: `['5d', '2c']` (`52o`)
- Final board: `[]`
- Pot: `750`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +750
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 600 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 136 (worst #4)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `14,200` -> `14,100`
- Hole: `['9s', 'Qh']` (`Q9o`)
- Final board: `[]`
- Pot: `700`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark_2 +700
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

### No-Aggressor seed 8242: match delta `-3,600`

#### Hand 129 (worst #1)

- Delta: `-9,300` chips
- Position/players: `UTG`, 6-handed, seat `0`
- Stack: `12,600` -> `3,300`
- Hole: `['Ah', 'As']` (`AA`)
- Final board: `['Jh', '8c', '4h', 'Tc', '9c']`
- Pot: `22,050`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `12,600` chips; biggest subject amount field: `12,600`
- Winner(s): The Shark +200, The Shark +150, The Shark +18400, TheCrystalline +3300
- Commentary: **Premium-stack or strong-value commitment; review sizing, but do not assume leak from result alone.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 4 | small_blind | 50 | |
| preflop | 5 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 1200 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | raise | 2760 | <- TheCrystalline |
| preflop | 1 | all_in | 9300 | |
| preflop | 0 | all_in | 12600 | <- TheCrystalline |

#### Hand 90 (worst #2)

- Delta: `-250` chips
- Position/players: `BTN`, 6-handed, seat `0`
- Stack: `12,250` -> `12,000`
- Hole: `['Ad', 'Qc']` (`AQo`)
- Final board: `[]`
- Pot: `1,550`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `250` chips; biggest subject amount field: `250`
- Winner(s): The Shark +1550
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 2 | big_blind | 100 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 1200 | |
| preflop | 2 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 76 (worst #3)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `11,950` -> `11,850`
- Hole: `['7c', 'Jd']` (`J7o`)
- Final board: `[]`
- Pot: `700`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark_2 +700
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 5 (worst #4)

- Delta: `-50` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,200` -> `10,150`
- Hole: `['4s', '9s']` (`94s`)
- Final board: `[]`
- Pot: `150`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +150
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

### No-Aggressor seed 4042: match delta `-2,500`

#### Hand 38 (worst #1)

- Delta: `-9,850` chips
- Position/players: `MP`, 6-handed, seat `0`
- Stack: `11,800` -> `1,950`
- Hole: `['Kc', 'Kd']` (`KK`)
- Final board: `['3s', 'Jd', 'Td', '2s', '3h']`
- Pot: `21,800`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `11,800` chips; biggest subject amount field: `11,800`
- Winner(s): The Shark_2 +200, The Shark_2 +150, The Shark_2 +19500, TheCrystalline +1950
- Commentary: **Premium-stack or strong-value commitment; review sizing, but do not assume leak from result alone.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 3 | small_blind | 50 | |
| preflop | 4 | big_blind | 100 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | raise | 1800 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 9000 | |
| preflop | 0 | all_in | 11800 | <- TheCrystalline |
| preflop | 5 | check | 0 | |
| preflop | 5 | check | 0 | |
| preflop | 5 | all_in | 850 | |

#### Hand 178 (worst #2)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `6,750` -> `6,650`
- Hole: `['6h', 'Ks']` (`K6o`)
- Final board: `[]`
- Pot: `700`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark_2 +700
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 5 (worst #3)

- Delta: `-50` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,350` -> `10,300`
- Hole: `['2h', '8s']` (`82o`)
- Final board: `[]`
- Pot: `150`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +150
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 11 (worst #4)

- Delta: `-50` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `10,500` -> `10,450`
- Hole: `['3h', 'Qd']` (`Q3o`)
- Final board: `[]`
- Pot: `150`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark +150
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

### No-Aggressor seed 9342: match delta `+958`

#### Hand 180 (worst #1)

- Delta: `-3,192` chips
- Position/players: `BTN`, 6-handed, seat `0`
- Stack: `13,400` -> `10,208`
- Hole: `['Ad', 'Tc']` (`ATo`)
- Final board: `['Ts', '3h', 'Ks', '7s', '6c']`
- Pot: `6,534`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `3,192` chips; biggest subject amount field: `1,782`
- Winner(s): The Shark_2 +200, The Shark_2 +150, The Shark_2 +6184
- Commentary: **Large showdown loss; inspect whether value/equity realization was justified or too thin.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 2 | big_blind | 100 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | call | 600 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| flop | 5 | raise | 810 | |
| flop | 0 | call | 810 | <- TheCrystalline |
| turn | 5 | raise | 1782 | |
| turn | 0 | call | 1782 | <- TheCrystalline |
| river | 5 | check | 0 | |
| river | 0 | check | 0 | <- TheCrystalline |

#### Hand 44 (worst #2)

- Delta: `-600` chips
- Position/players: `MP`, 6-handed, seat `0`
- Stack: `10,900` -> `10,300`
- Hole: `['6d', '6c']` (`66`)
- Final board: `['3d', 'Jd', '9c', 'Qh']`
- Pot: `2,160`; saw flop: `True`; saw showdown: `False`
- Subject commitment estimate: `600` chips; biggest subject amount field: `600`
- Winner(s): The Shark_2 +2160
- Commentary: **Folded before showdown; likely disciplined loss unless prior call/raise created avoidable exposure.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 3 | small_blind | 50 | |
| preflop | 4 | big_blind | 100 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | call | 600 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| flop | 5 | check | 0 | |
| flop | 0 | check | 0 | <- TheCrystalline |
| turn | 5 | raise | 810 | |
| turn | 0 | fold | 0 | <- TheCrystalline |

#### Hand 161 (worst #3)

- Delta: `-250` chips
- Position/players: `SB`, 6-handed, seat `0`
- Stack: `13,200` -> `12,950`
- Hole: `['As', '6s']` (`A6s`)
- Final board: `[]`
- Pot: `1,450`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `250` chips; biggest subject amount field: `250`
- Winner(s): The Shark +1450
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | fold | 0 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 1200 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

#### Hand 88 (worst #4)

- Delta: `-100` chips
- Position/players: `BB`, 6-handed, seat `0`
- Stack: `11,050` -> `10,950`
- Hole: `['Td', '7h']` (`T7o`)
- Final board: `[]`
- Pot: `700`; saw flop: `False`; saw showdown: `False`
- Subject commitment estimate: `0` chips; biggest subject amount field: `0`
- Winner(s): The Shark_2 +700
- Commentary: **Small loss or breakeven hand; likely normal blind/position churn unless repeated.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 5 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | fold | 0 | |
| preflop | 2 | fold | 0 | |
| preflop | 3 | fold | 0 | |
| preflop | 4 | fold | 0 | |
| preflop | 5 | raise | 600 | |
| preflop | 0 | fold | 0 | <- TheCrystalline |

## Five-Aggressor Representative Busts

Five-Aggressor busts found in 100 seeds: `38`. Showing `10` representative bust hands for manual review.

| Seed | Bust Hand | Match Delta | Pot | Hole | Board |
|---:|---:|---:|---:|---|---|
| 5542 | 3 | -10,000 | 26,750 | `['Ac', 'Ad']` | `['2h', 'Jc', 'Js', 'Th', '4d']` |
| 7342 | 4 | -10,000 | 44,164 | `['Jc', '4c']` | `['Jh', '6d', '2s', '9s', '5h']` |
| 2042 | 5 | -10,000 | 52,146 | `['Qc', '5c']` | `['4c', '2h', 'Qh', '7h', '2s']` |
| 1842 | 53 | -10,000 | 31,300 | `['Qd', '4s']` | `['4c', '8d', '3h', '8c', '7d']` |
| 1142 | 56 | -10,000 | 60,000 | `['2s', 'Ac']` | `['Td', 'Ah', '6h', 'Th', '5s']` |
| 1942 | 60 | -10,000 | 53,771 | `['Jc', 'As']` | `['3d', 'Tc', '2d', '5h', '9d']` |
| 142 | 129 | -10,000 | 60,000 | `['Td', 'Ad']` | `['2s', 'As', 'Jh', '8s', '5d']` |
| 8742 | 18 | -10,000 | 60,000 | `['8h', '9h']` | `['Js', 'Kd', '6s', '8d', 'Jc']` |
| 7042 | 20 | -10,000 | 60,000 | `['As', 'Ah']` | `['Js', 'Ks', 'Qc', '9h', '7d']` |
| 4442 | 46 | -10,000 | 60,000 | `['Kh', '9h']` | `['5h', '2h', 'Th', 'Ts', 'Js']` |

### Five-Aggressor seed 5542, bust hand 3: match delta `-10,000`

#### Hand 3 (bust hand)

- Delta: `-9,850` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `9,850` -> `0`
- Hole: `['Ac', 'Ad']` (`AA`)
- Final board: `['2h', 'Jc', 'Js', 'Th', '4d']`
- Pot: `26,750`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `4,500` chips; biggest subject amount field: `4,500`
- Winner(s): The Aggressor_5 +19700, The Aggressor_5 +7050
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 400 | |
| preflop | 0 | raise | 1200 | <- TheCrystalline |
| preflop | 1 | call | 800 | |
| flop | 0 | raise | 1800 | <- TheCrystalline |
| flop | 1 | call | 1800 | |
| turn | 0 | raise | 4500 | <- TheCrystalline |
| turn | 1 | call | 4500 | |
| river | 0 | all_in | 2350 | <- TheCrystalline |
| river | 1 | raise | 9400 | |

### Five-Aggressor seed 7342, bust hand 4: match delta `-10,000`

#### Hand 4 (bust hand)

- Delta: `-11,938` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `11,938` -> `0`
- Hole: `['Jc', '4c']` (`J4s`)
- Final board: `['Jh', '6d', '2s', '9s', '5h']`
- Pot: `44,164`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `11,688` chips; biggest subject amount field: `11,688`
- Winner(s): The Aggressor_5 +23876, The Aggressor_5 +20288
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | call | 150 | |
| flop | 1 | check | 0 | |
| flop | 0 | raise | 330 | <- TheCrystalline |
| flop | 1 | raise | 2640 | |
| flop | 0 | raise | 5242 | <- TheCrystalline |
| flop | 1 | raise | 31376 | |
| flop | 0 | all_in | 11688 | <- TheCrystalline |
| flop | 1 | raise | 200 | |
| flop | 1 | raise | 400 | |

### Five-Aggressor seed 2042, bust hand 5: match delta `-10,000`

#### Hand 5 (bust hand)

- Delta: `-21,612` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `21,612` -> `0`
- Hole: `['Qc', '5c']` (`Q5s`)
- Final board: `['4c', '2h', 'Qh', '7h', '2s']`
- Pot: `52,146`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `21,012` chips; biggest subject amount field: `21,012`
- Winner(s): The Aggressor_3 +43224, The Aggressor_3 +8922
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 600 | |
| preflop | 0 | call | 500 | <- TheCrystalline |
| flop | 0 | raise | 792 | <- TheCrystalline |
| flop | 1 | raise | 3168 | |
| flop | 0 | raise | 6573 | <- TheCrystalline |
| flop | 1 | raise | 29934 | |
| flop | 0 | all_in | 21012 | <- TheCrystalline |
| flop | 1 | check | 0 | |
| flop | 1 | check | 0 | |

### Five-Aggressor seed 1842, bust hand 53: match delta `-10,000`

#### Hand 53 (bust hand)

- Delta: `-15,650` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `15,650` -> `0`
- Hole: `['Qd', '4s']` (`Q4o`)
- Final board: `['4c', '8d', '3h', '8c', '7d']`
- Pot: `31,300`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `9,706` chips; biggest subject amount field: `9,706`
- Winner(s): The Aggressor +31300
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | call | 50 | |
| preflop | 0 | check | 0 | <- TheCrystalline |
| flop | 0 | raise | 100 | <- TheCrystalline |
| flop | 1 | raise | 600 | |
| flop | 0 | call | 500 | <- TheCrystalline |
| turn | 0 | raise | 630 | <- TheCrystalline |
| turn | 1 | raise | 5040 | |
| turn | 0 | raise | 9706 | <- TheCrystalline |
| turn | 1 | call | 4666 | |
| river | 0 | all_in | 5244 | <- TheCrystalline |
| river | 1 | call | 5244 | |

### Five-Aggressor seed 1142, bust hand 56: match delta `-10,000`

#### Hand 56 (bust hand)

- Delta: `-23,208` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `23,208` -> `0`
- Hole: `['2s', 'Ac']` (`A2o`)
- Final board: `['Td', 'Ah', '6h', 'Th', '5s']`
- Pot: `60,000`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `22,958` chips; biggest subject amount field: `22,958`
- Winner(s): The Aggressor_3 +46416, The Aggressor_3 +13584
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | call | 150 | |
| flop | 1 | raise | 300 | |
| flop | 0 | raise | 900 | <- TheCrystalline |
| flop | 1 | raise | 3000 | |
| flop | 0 | raise | 6300 | <- TheCrystalline |
| flop | 1 | all_in | 36542 | |
| flop | 0 | all_in | 22958 | <- TheCrystalline |

### Five-Aggressor seed 1942, bust hand 60: match delta `-10,000`

#### Hand 60 (bust hand)

- Delta: `-19,925` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `19,925` -> `0`
- Hole: `['Jc', 'As']` (`AJo`)
- Final board: `['3d', 'Tc', '2d', '5h', '9d']`
- Pot: `53,771`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `17,255` chips; biggest subject amount field: `17,255`
- Winner(s): The Aggressor +39850, The Aggressor +13921
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | call | 150 | |
| flop | 1 | raise | 400 | |
| flop | 0 | raise | 805 | <- TheCrystalline |
| flop | 1 | raise | 2420 | |
| flop | 0 | call | 1615 | <- TheCrystalline |
| turn | 1 | raise | 300 | |
| turn | 0 | raise | 4022 | <- TheCrystalline |
| turn | 1 | raise | 30976 | |
| turn | 0 | all_in | 17255 | <- TheCrystalline |
| turn | 1 | raise | 200 | |

### Five-Aggressor seed 142, bust hand 129: match delta `-10,000`

#### Hand 129 (bust hand)

- Delta: `-11,183` chips
- Position/players: `BB`, 2-handed, seat `0`
- Stack: `11,183` -> `0`
- Hole: `['Td', 'Ad']` (`ATs`)
- Final board: `['2s', 'As', 'Jh', '8s', '5d']`
- Pot: `60,000`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `10,583` chips; biggest subject amount field: `10,583`
- Winner(s): The Aggressor +22366, The Aggressor +37634
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 1 | small_blind | 50 | |
| preflop | 0 | big_blind | 100 | <- TheCrystalline |
| preflop | 1 | raise | 600 | |
| preflop | 0 | call | 500 | <- TheCrystalline |
| flop | 0 | raise | 900 | <- TheCrystalline |
| flop | 1 | raise | 5400 | |
| flop | 0 | all_in | 10583 | <- TheCrystalline |
| flop | 1 | all_in | 48217 | |

### Five-Aggressor seed 8742, bust hand 18: match delta `-10,000`

#### Hand 18 (bust hand)

- Delta: `-9,532` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `9,532` -> `0`
- Hole: `['8h', '9h']` (`98s`)
- Final board: `['Js', 'Kd', '6s', '8d', 'Jc']`
- Pot: `60,000`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `9,082` chips; biggest subject amount field: `9,082`
- Winner(s): The Aggressor +19064, The Aggressor +40936
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | call | 150 | |
| flop | 1 | raise | 200 | |
| flop | 0 | call | 200 | <- TheCrystalline |
| turn | 1 | raise | 300 | |
| turn | 0 | raise | 1200 | <- TheCrystalline |
| turn | 1 | raise | 4200 | |
| turn | 0 | raise | 8925 | <- TheCrystalline |
| turn | 1 | all_in | 50018 | |
| turn | 0 | all_in | 9082 | <- TheCrystalline |

### Five-Aggressor seed 7042, bust hand 20: match delta `-10,000`

#### Hand 20 (bust hand)

- Delta: `-25,450` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `25,450` -> `0`
- Hole: `['As', 'Ah']` (`AA`)
- Final board: `['Js', 'Ks', 'Qc', '9h', '7d']`
- Pot: `60,000`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `25,450` chips; biggest subject amount field: `25,450`
- Winner(s): The Aggressor_3 +50900, The Aggressor_3 +9100
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | raise | 1200 | |
| preflop | 0 | raise | 2760 | <- TheCrystalline |
| preflop | 1 | raise | 12960 | |
| preflop | 0 | all_in | 25450 | <- TheCrystalline |
| preflop | 1 | all_in | 34550 | |

### Five-Aggressor seed 4442, bust hand 46: match delta `-10,000`

#### Hand 46 (bust hand)

- Delta: `-18,429` chips
- Position/players: `SB`, 2-handed, seat `0`
- Stack: `18,429` -> `0`
- Hole: `['Kh', '9h']` (`K9s`)
- Final board: `['5h', '2h', 'Th', 'Ts', 'Js']`
- Pot: `60,000`; saw flop: `True`; saw showdown: `True`
- Subject commitment estimate: `13,431` chips; biggest subject amount field: `13,431`
- Winner(s): The Aggressor_3 +36858, The Aggressor_3 +23142
- Commentary: **Pathological no-fold multiway variance spot; useful for robustness review, not normal-field tuning.**

| Street | Seat | Action | Amount | Note |
|---|---:|---|---:|---|
| preflop | 0 | small_blind | 50 | <- TheCrystalline |
| preflop | 1 | big_blind | 100 | |
| preflop | 0 | raise | 250 | <- TheCrystalline |
| preflop | 1 | call | 150 | |
| flop | 1 | raise | 400 | |
| flop | 0 | raise | 1075 | <- TheCrystalline |
| flop | 1 | raise | 7000 | |
| flop | 0 | raise | 13431 | <- TheCrystalline |
| flop | 1 | call | 6431 | |
| turn | 1 | raise | 300 | |
| turn | 0 | all_in | 4748 | <- TheCrystalline |
| turn | 1 | all_in | 27890 | |

## Initial Read

- G5 non-winning seeds should be reviewed for repeated large-showdown commitments rather than individual outcomes.
- No-Aggressor worst seeds are the best candidates for real patch-worthy leaks because that field resembles a more normal qualifier table.
- Five-Aggressor busts mostly test survival in absurd no-fold multiway pots; only patch from them if the same mistake also appears in normal fields.

Generation runtime: `89.1s`.
