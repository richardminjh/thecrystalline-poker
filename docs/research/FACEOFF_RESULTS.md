# Poker Bot Face-off Results

**Date:** 2026-04-25 10:36:18
**Setup:** 7 bots, all-vs-all heads-up round robin, 8 seeds per pairing, 200 hands per match.
**Total matches:** 168

## Chart

![face-off chart](faceoff_chart.png)

## Results table (sorted by bb/100 avg)

| # | Bot | Tier | bb/100 avg | median | worst | best | std | win % | record | max ms | err |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | **Aggressor** | reference | **+1966.16** | +833.33 | -5000.00 | +10000.00 | 3182.2 | 83.3% | 40-8-0 | 0.1 | 0 |
| 2 | **Pluribus-Lite** | sota | **+224.43** | +31.00 | -3333.33 | +10000.00 | 1871.0 | 62.5% | 30-18-0 | 26.2 | 0 |
| 3 | **Shark** | reference | **-93.14** | -13.62 | -1111.11 | +41.50 | 204.8 | 12.5% | 6-42-0 | 0.5 | 0 |
| 4 | **RexFold-v1** | ours | **-292.08** | -0.75 | -5000.00 | +2000.00 | 1474.4 | 50.0% | 24-24-0 | 169.9 | 0 |
| 5 | **MIT-Winner** | community | **-378.06** | -11.88 | -10000.00 | +3333.33 | 1622.8 | 50.0% | 24-24-0 | 15.6 | 0 |
| 6 | **Neuron-Poker** | community | **-548.35** | -35.00 | -10000.00 | +5000.00 | 2055.1 | 47.9% | 23-25-0 | 12.6 | 0 |
| 7 | **RexFold-Champion** | ours | **-878.95** | -57.05 | -10000.00 | +1250.00 | 2572.3 | 43.8% | 21-27-0 | 169.8 | 0 |

## Tier definitions

- **ours** — RexFold-v1 (hand-tuned baseline) and RexFold-Champion (Ralph-Loop evolved gen-1 winner)
- **sota** — Lite implementations of published research bots: Pluribus, Slumbot, DeepStack, DecisionHoldem
- **community** — Public-archetype bots: MIT Pokerbots winner template, dickreuter/neuron_poker style
- **reference** — The 5 bots shipped with the fullhouse-engine (Aggressor, Mathematician, Shark, Template, Pot-Odds-B)

## Method notes

- All matches run via `harness/arena.py` in-process (Windows-compatible; no Docker subprocess).
- bb/100 = (final_chip_delta / 100 BB) / hands_played × 100. Higher is better.
- std is across pairings of pairings — captures variance from all-in flips.
- Engine constraints honoured for every bot: 2s decision wall, 256 MB RAM, allowed libs only.

## SOTA-lite caveats

These are NOT the real Pluribus / Slumbot / DeepStack / DecisionHoldem.
They implement the *algorithmic ingredients* (blueprint policy, depth-limited search, action abstraction with bucket strategy, continual re-solving, multi-range safe solving) but at the scale that fits in a hackathon-grade single-file Python bot. 
The real systems each took 3–8 days of self-play training on multi-CPU clusters.