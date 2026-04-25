"""Monte-Carlo end-outcome benchmark.

Plays a heads-up round-robin across N seeded decks per pairing.
Reports ONLY the end outcomes (avg bb/100, win-rate, total chips).
"""
from __future__ import annotations

import argparse
import sys
import statistics
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from harness.arena import play_match  # noqa: E402


def benchmark(bots, n_seeds, hands, base_seed=42):
    """Returns: per-bot {name -> {bb_per_100, total_delta, wins, matches}}."""
    table: dict = {}
    pairings = []
    n = len(bots)
    for i in range(n):
        for j in range(i + 1, n):
            for s in range(n_seeds):
                pairings.append((i, j, base_seed + s * 10_000 + (i * 100 + j) * 7))

    print(f"[mc] {len(pairings)} matches: {n} bots × {n_seeds} seeds, {hands} hands each")
    t0 = time.time()
    for k, (i, j, seed) in enumerate(pairings):
        try:
            res = play_match(bots[i], bots[j], hands=hands, seed=seed)
        except Exception as e:
            print(f"  [pair {i}v{j} seed {seed}] FAILED: {e}")
            continue
        for s in (res.bot_a, res.bot_b):
            t = table.setdefault(s.name, {
                "name": s.name, "path": s.path,
                "deltas": [], "wins": 0, "losses": 0, "ties": 0,
                "matches": 0, "decisions": 0, "max_ms": 0.0, "errors": 0,
            })
            bb = (s.delta / 100.0) / max(res.hands_played, 1) * 100.0
            t["deltas"].append(bb)
            t["matches"] += 1
            if s.delta > 0:
                t["wins"] += 1
            elif s.delta < 0:
                t["losses"] += 1
            else:
                t["ties"] += 1
            t["decisions"] += s.decisions
            t["max_ms"] = max(t["max_ms"], s.max_decision_ms)
            t["errors"] += s.exceptions + s.illegal + s.timeouts
        if (k + 1) % 10 == 0:
            print(f"  [{k + 1}/{len(pairings)}] elapsed {time.time() - t0:.0f}s")
    print(f"[mc] done in {time.time() - t0:.0f}s")

    rows = []
    for t in table.values():
        d = t["deltas"]
        rows.append({
            "name": t["name"],
            "matches": t["matches"],
            "wins": t["wins"],
            "losses": t["losses"],
            "ties": t["ties"],
            "win_rate": t["wins"] / max(t["matches"], 1),
            "bb_per_100_avg": sum(d) / max(len(d), 1),
            "bb_per_100_median": statistics.median(d) if d else 0,
            "bb_per_100_std": statistics.stdev(d) if len(d) > 1 else 0,
            "bb_per_100_worst": min(d) if d else 0,
            "bb_per_100_best": max(d) if d else 0,
            "max_ms": t["max_ms"],
            "errors": t["errors"],
        })
    rows.sort(key=lambda r: -r["bb_per_100_avg"])
    return rows


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--bots", nargs="+", required=True)
    p.add_argument("--seeds", type=int, default=8)
    p.add_argument("--hands", type=int, default=200)
    args = p.parse_args()

    rows = benchmark(args.bots, args.seeds, args.hands)
    print()
    print(f"{'Bot':<24} {'bb/100 avg':>11} {'median':>9} {'worst':>9} {'std':>9} {'win %':>7} {'matches':>8} {'maxms':>7}")
    print("-" * 92)
    for r in rows:
        print(f"{r['name']:<24} "
              f"{r['bb_per_100_avg']:+11.2f} "
              f"{r['bb_per_100_median']:+9.2f} "
              f"{r['bb_per_100_worst']:+9.2f} "
              f"{r['bb_per_100_std']:9.1f} "
              f"{r['win_rate']*100:6.1f}% "
              f"{r['wins']}-{r['losses']}-{r['ties']:<4} "
              f"{r['max_ms']:6.1f}")


if __name__ == "__main__":
    main()
