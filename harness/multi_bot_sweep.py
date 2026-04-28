"""Run a sweep, rotating the subject across all 6 bots, to see per-bot performance.

Slower than a single-pass approach (6x runtime) but uses our proven match_log
harness rather than re-implementing engine integration.
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from harness.match_log import play_logged_match


def run_sweep(bot_paths: list[str], seeds: list[int], hands: int):
    n_bots = len(bot_paths)
    bot_labels = [Path(p).parent.name for p in bot_paths]
    # Disambiguate duplicates
    seen = {}
    for i, label in enumerate(bot_labels):
        if label in seen:
            seen[label] += 1
            bot_labels[i] = f"{label}_{seen[label]}"
        else:
            seen[label] = 1

    per_bot_deltas: dict[str, list[int]] = {label: [] for label in bot_labels}

    print(f"Running {n_bots} subject-rotations × {len(seeds)} seeds = {n_bots * len(seeds)} matches...")

    for subj_idx in range(n_bots):
        subj_label = bot_labels[subj_idx]
        print(f"  Sweep {subj_idx+1}/{n_bots}: subject={subj_label}")
        for s in seeds:
            log = play_logged_match(bot_paths, subject_index=subj_idx, hands=hands, seed=s)
            total = sum(h.subject_delta for h in log.hands)
            per_bot_deltas[subj_label].append(total)

    print(f"\n=== Per-bot performance: {len(seeds)} seeds × {hands} hands × 6-max ===\n")
    print(f"{'bot':<25} {'mean':>10} {'median':>10} {'stdev':>10} {'wins':>10} {'busts':>10}")
    print("-" * 80)
    for label in bot_labels:
        d = per_bot_deltas[label]
        if not d:
            continue
        mean = statistics.mean(d)
        median = statistics.median(d)
        stdev = statistics.stdev(d) if len(d) > 1 else 0
        wins = sum(1 for x in d if x > 0)
        busts = sum(1 for x in d if x <= -10000)
        print(f"{label:<25} {mean:>+10,.0f} {median:>+10,.0f} {stdev:>10,.0f} {wins:>5}/{len(d):<3} {busts:>5}/{len(d):<3}")
    print()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+")
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--seed-step", type=int, default=100)
    parser.add_argument("--hands", type=int, default=200)
    args = parser.parse_args()

    seeds = [args.seed_base + i * args.seed_step for i in range(args.seeds)]
    run_sweep(args.bots, seeds=seeds, hands=args.hands)


if __name__ == "__main__":
    main()