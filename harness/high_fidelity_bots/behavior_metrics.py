"""Behavior metrics for high-fidelity opponent validation.

This reports coarse style frequencies so partial ports can be compared against
source-faithful runs when those become available.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from harness.match_log import play_logged_match  # noqa: E402
from bot2.util.street import tag_streets  # noqa: E402


def summarize(bot_paths: list[str], subject_index: int, hands: int, seed: int) -> dict:
    log = play_logged_match(bot_paths, subject_index=subject_index, hands=hands, seed=seed)
    hands_seen = len(log.hands)
    vpip = pfr = three_bet = aggressive = faced = calls = folds = raises = 0
    raise_sizes: list[int] = []

    for hand in log.hands:
        actions = tag_streets(hand.actions, n_players=hand.n_active)
        subject_preflop = [
            a for a in actions
            if a.get("seat") == hand.subject_seat and a.get("street") == "preflop"
        ]
        non_blind = [a for a in subject_preflop if a.get("action") not in ("small_blind", "big_blind", "blind")]
        if any(a.get("action") in ("call", "raise", "all_in") for a in non_blind):
            vpip += 1
        if any(a.get("action") in ("raise", "all_in") for a in non_blind):
            pfr += 1
        preflop_raises_before = 0
        for action in actions:
            if action.get("street") != "preflop":
                continue
            if action.get("seat") == hand.subject_seat and action.get("action") in ("raise", "all_in") and preflop_raises_before >= 1:
                three_bet += 1
                break
            if action.get("action") in ("raise", "all_in"):
                preflop_raises_before += 1

        for action in actions:
            if action.get("seat") != hand.subject_seat:
                continue
            name = action.get("action")
            if name in ("raise", "bet", "all_in"):
                aggressive += 1
                raises += 1
                amount = action.get("amount")
                if isinstance(amount, int):
                    raise_sizes.append(amount)
            elif name == "call":
                calls += 1
            elif name == "fold":
                folds += 1
            if name in ("call", "fold", "raise", "all_in"):
                faced += 1

    return {
        "subject": log.subject_id,
        "hands": hands_seen,
        "vpip": vpip / max(hands_seen, 1),
        "pfr": pfr / max(hands_seen, 1),
        "three_bet": three_bet / max(hands_seen, 1),
        "aggression_action_rate": aggressive / max(faced, 1),
        "call_rate": calls / max(faced, 1),
        "fold_rate": folds / max(faced, 1),
        "raise_count": raises,
        "raise_size_mean": sum(raise_sizes) / max(len(raise_sizes), 1),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+")
    parser.add_argument("--subject-index", type=int, default=0)
    parser.add_argument("--hands", type=int, default=200)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    result = summarize(args.bots, args.subject_index, args.hands, args.seed)
    print(f"Subject: {result['subject']} | hands={result['hands']}")
    for key in ("vpip", "pfr", "three_bet", "aggression_action_rate", "call_rate", "fold_rate"):
        print(f"{key:24s} {result[key] * 100:6.1f}%")
    print(f"{'raise_count':24s} {result['raise_count']:6d}")
    print(f"{'raise_size_mean':24s} {result['raise_size_mean']:6.1f}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
