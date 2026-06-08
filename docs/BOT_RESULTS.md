# TheCrystalline Results Snapshot

Last updated: 2026-06-08

This document summarizes the public validation state for the final
TheCrystalline implementation. The numbers here are regression evidence, not a
guarantee of future tournament performance.

## Bot Identity

| Field | Value |
|---|---|
| Bot name | TheCrystalline |
| Active package | `bot2` |
| Engine interface | `decide(game_state: dict) -> dict` |
| Upload artifact | generated `submission/bot.py` |
| Main target | six-max Fullhouse tournament fields |

## Final Submission Audit

The final tournament candidate was validated as a generated single-file bot
with these checks:

| Check | Result |
|---|---:|
| `tests/bot2/test_*.py` | 265 / 265 passed |
| `tests/test_compliance.py` | passed |
| `tests/bot2/test_postflop_cap.py` | 44 / 44 passed |
| `tests/bot2/test_postflop.py` | 22 / 22 passed |
| `tests/bot2/test_decide.py` | 10 / 10 passed |
| Compliance latency | p99 around 2-5 ms locally |
| Sandbox smoke test | zero bot errors |

Compliance coverage includes:

- correct one-argument `decide(game_state)` signature;
- valid action dictionaries only;
- malformed-state fallback;
- no forbidden network imports;
- no runtime file I/O;
- decision latency far below the Fullhouse timeout.

## Tournament Hand-History Stress Audit

Qualifier hand histories were used to identify repeated large-loss patterns and
to test the final risk layer against reconstructed decision states. The audit
focused on whether the new bot changed avoidable losses while preserving large
winners.

| Audit Item | Result |
|---|---:|
| Replayable delta hands | 355 |
| Unique match logs | 22 |
| Top losses reviewed | 50 |
| Top wins reviewed | 50 |
| Synthetic avoidable-bust/value scenarios | 10 / 10 passed |
| Top 50 win hands where final bot majority-folded last decision | 0 / 50 |

Most important changed loss patterns:

- weak top pair on paired boards now folds to large turn pressure;
- weak top pair on connected boards no longer escalates raise wars;
- second pair and board-assisted two pair fold large river barrels;
- marginal made hands after turn raise wars check or fold instead of shoving;
- exposed straights/trips/two-pair on four-flush or super-connected boards are
  no longer treated as automatic stack-off hands.

The audit intentionally did not turn every losing hand into a fold. The bot
still commits with full house or better, real flushes, clean sets, strong value
on dry boards, and premium preflop holdings.

## Strategy A/B Summary

Two broad ideas were tested and rejected or narrowed before the final version:

| Idea | Outcome |
|---|---|
| Broad top-pair anti-bust cap | Too likely to remove profitable stack-offs; narrowed into pressure-specific turn/river caps. |
| Full multiway equity enumeration | Theoretically cleaner but not clearly better in local A/B; retained simpler primary-range equity with a conservative multiway discount. |

The final accepted direction was a coherent finals risk layer rather than a
general passivity patch. It only intervenes when board texture, hand class, and
opponent pressure all point to high terminal risk.

## Local Benchmark Context

Earlier local benchmark suites showed TheCrystalline was profitable across
normal reference fields and broad zoo fields, with the highest variance against
artificial no-fold aggressor tables. Those results motivated the final safety
work but should be read cautiously:

- zoo bots are useful for regression coverage, not leaderboard prediction;
- high-fidelity adapters are approximations unless explicitly marked
  source-faithful;
- public tournament fields can differ sharply from local opponents;
- hand-history audits are better for finding repeated tactical leaks than for
  estimating exact future EV.

## Current Read

The final bot is best described as:

- aggressive with strong preflop and postflop value;
- conservative when facing credible turn/river pressure with marginal made
  hands;
- robust to malformed engine states and submission packaging constraints;
- still vulnerable to normal poker variance and unavoidable coolers.

The next high-value work would be deeper multiway modeling and more principled
river range construction, but neither was clean enough to ship during the final
tournament window.
