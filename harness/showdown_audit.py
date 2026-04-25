"""Audit showdowns to understand the 16% win-at-SD rate.

For each showdown we participated in:
- Did we win?
- What was our hand (hole + final board)?
- How big was the pot we won/lost?
- Did the hand involve an all-in (coolers vs played-down)?
"""
from __future__ import annotations

import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from harness.match_log import play_logged_match, MatchLog


def categorize_hand(hole: list[str], board: list[str]) -> str:
    """Coarse hand-strength bucket considering only what we genuinely contribute.

    A hand is "ours" only if it uses at least one of our hole cards. Pure
    board hands (5-card straight/flush/etc on board) are classified as
    "playing_board" — we're chopping or losing depending on opponent.
    """
    if len(hole) < 2 or len(board) < 5:
        return "incomplete"

    # Best classification using all 7 cards
    full = _classify_5_of_7(hole + board)

    # Best classification using only the board (5 cards)
    board_only = _classify_5_of_7(board)

    # If full hand class equals board-only class, we're playing the board
    # (our hole cards don't improve it)
    if full == board_only:
        return "playing_board"

    return full


def _classify_5_of_7(cards: list[str]) -> str:
    """Coarse classifier for 5-7 card hand."""
    if not cards:
        return "high_card"
    ranks = [c[0] for c in cards]
    suits = [c[1] for c in cards]
    rank_count = Counter(ranks)
    suit_count = Counter(suits)
    counts = sorted(rank_count.values(), reverse=True)

    has_flush = max(suit_count.values()) >= 5
    rv = "23456789TJQKA"
    rank_idxs = sorted(set(rv.index(r) for r in ranks))
    if 12 in rank_idxs:
        rank_idxs = [-1] + rank_idxs
    has_straight = False
    for i in range(len(rank_idxs) - 4):
        if rank_idxs[i + 4] - rank_idxs[i] == 4:
            has_straight = True
            break

    if counts[0] == 4:
        return "quads"
    if counts[0] == 3 and counts[1] >= 2:
        return "full_house"
    if has_flush:
        return "flush"
    if has_straight:
        return "straight"
    if counts[0] == 3:
        return "trips"
    if counts[0] == 2 and counts[1] == 2:
        return "two_pair"
    if counts[0] == 2:
        return "pair"
    return "high_card"


def is_all_in_hand(actions: list[dict]) -> bool:
    """Did anyone go all-in this hand?"""
    return any(a.get("action") == "all_in" for a in actions)


def audit_showdowns(bot_paths: list[str], seeds: list[int], hands: int = 200):
    showdowns = []
    for s in seeds:
        log = play_logged_match(bot_paths, subject_index=0, hands=hands, seed=s)
        for h in log.hands:
            if not h.saw_showdown:
                continue
            we_won = any(
                w.get("bot_id") == log.subject_id and w.get("amount", 0) > 0
                for w in h.winners
            )
            our_chip_change = h.subject_delta
            went_all_in = is_all_in_hand(h.actions)
            hand_class = categorize_hand(h.subject_hole, h.final_board)
            showdowns.append({
                "seed": s, "hand_idx": h.hand_idx,
                "hole": h.subject_hole, "board": h.final_board,
                "our_class": hand_class, "won": we_won,
                "delta": our_chip_change, "all_in": went_all_in,
                "n_active": h.n_active,
            })

    n = len(showdowns)
    if n == 0:
        print("No showdowns recorded.")
        return

    n_won = sum(1 for s in showdowns if s["won"])
    n_allin = sum(1 for s in showdowns if s["all_in"])
    n_won_allin = sum(1 for s in showdowns if s["won"] and s["all_in"])
    n_won_played = sum(1 for s in showdowns if s["won"] and not s["all_in"])
    n_played = n - n_allin

    print(f"\n=== Showdown audit: {n} showdowns across {len(seeds)} matches ===")
    print(f"\nOverall: won {n_won}/{n} ({n_won/n*100:.0f}%)")
    print(f"\nBy all-in status:")
    print(f"  All-in showdowns:    {n_allin:>4}  won {n_won_allin}/{n_allin} ({n_won_allin/max(n_allin,1)*100:.0f}%)")
    print(f"  Played-down:         {n_played:>4}  won {n_won_played}/{n_played} ({n_won_played/max(n_played,1)*100:.0f}%)")

    # By hand class
    classes = Counter(s["our_class"] for s in showdowns)
    print(f"\nBy hand class at showdown:")
    for cls in ["high_card", "pair", "pocket_pair", "two_pair", "trips",
                "straight", "flush", "full_house", "quads", "incomplete"]:
        if cls not in classes:
            continue
        cls_total = sum(1 for s in showdowns if s["our_class"] == cls)
        cls_won = sum(1 for s in showdowns if s["our_class"] == cls and s["won"])
        cls_delta = sum(s["delta"] for s in showdowns if s["our_class"] == cls)
        print(f"  {cls:15s}  count={cls_total:>3}  won={cls_won:>3} ({cls_won/cls_total*100:>3.0f}%)  net_delta={cls_delta:+,}")

    # Worst losing showdowns
    losses = sorted([s for s in showdowns if not s["won"]], key=lambda x: x["delta"])[:5]
    print(f"\nTop 5 losing showdowns:")
    for l in losses:
        print(f"  seed={l['seed']} hand={l['hand_idx']} {l['hole']}→{l['board']} class={l['our_class']} delta={l['delta']:+,} all_in={l['all_in']}")

    # Best winning showdowns
    wins = sorted([s for s in showdowns if s["won"]], key=lambda x: -x["delta"])[:5]
    print(f"\nTop 5 winning showdowns:")
    for w in wins:
        print(f"  seed={w['seed']} hand={w['hand_idx']} {w['hole']}→{w['board']} class={w['our_class']} delta={w['delta']:+,} all_in={w['all_in']}")


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+")
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--hands", type=int, default=200)
    args = parser.parse_args()
    seeds = [args.seed_base + i * 100 for i in range(args.seeds)]
    audit_showdowns(args.bots, seeds=seeds, hands=args.hands)


if __name__ == "__main__":
    main()