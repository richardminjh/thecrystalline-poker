"""Audit busted matches to identify the hand that broke us.

For every seed where the subject ended at 0 chips, find the hand where
they busted and dump full action context. Categorize each bust by its
proximate cause:
  - preflop_cooler: lost preflop with strong hand (AA/KK/QQ/AK shoves)
  - preflop_overcommit: lost preflop with marginal hand (e.g. JJ vs 3-bet)
  - flop_cooler: got it in on flop with strong hand, lost on runout
  - flop_marginal: got committed on flop with marginal hand
  - turn_river_decision: lost via turn/river call after flop
  - small_bleed: bust came from many small losses, not one big hand

Usage:
  python harness/bust_audit.py bot2/bot.py <opp1> <opp2> <opp3> <opp4> <opp5> \\
    --seeds 100 --hands 200 --seed-base 42
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from harness.match_log import play_logged_match


def categorize_bust(hand) -> str:
    """Categorize a busted hand by what street the loss was decided on."""
    actions = hand.actions
    subject_seat = hand.subject_seat
    
    # Find subject's last action
    subject_actions = [a for a in actions if a.get("seat") == subject_seat]
    if not subject_actions:
        return "unknown_no_subject_action"
    
    last_subj_action = subject_actions[-1]
    
    # Determine which street the busting action was on
    from bot2.util.street import tag_streets
    tagged = tag_streets(actions, n_players=hand.n_active)
    
    # Find where in the action log subject's largest commitment happened
    subj_amounts = [(i, a) for i, a in enumerate(tagged)
                    if a.get("seat") == subject_seat
                    and a.get("action") in ("call", "raise", "all_in")]
    if not subj_amounts:
        return "no_voluntary_action"
    
    biggest = max(subj_amounts, key=lambda x: x[1].get("amount", 0))
    street = biggest[1].get("street", "preflop")
    
    # Classify hand strength (rough)
    hole = hand.subject_hole
    if not hole or len(hole) != 2:
        return f"{street}_unknown"
    
    is_premium = hole[0][0] == hole[1][0] and hole[0][0] in "AKQ"  # AA/KK/QQ
    is_strong = (
        is_premium
        or (hole[0][0] in "AK" and hole[1][0] in "AKQ")  # AKs/AKo/AQs
        or (hole[0][0] == hole[1][0] and hole[0][0] in "JT")  # JJ/TT
    )
    
    if street == "preflop":
        if is_premium:
            return "preflop_cooler_premium"
        if is_strong:
            return "preflop_cooler_strong"
        return "preflop_overcommit"
    
    if street == "flop":
        if is_strong or is_premium:
            return "flop_cooler"
        return "flop_marginal"
    
    if street in ("turn", "river"):
        return f"{street}_decision"
    
    return f"{street}_other"


def find_bust_hand(log) -> tuple[int, object] | None:
    """Find the hand_idx where subject went from non-zero to zero chips."""
    prev_stack = None
    for h in log.hands:
        if prev_stack is not None and prev_stack > 0 and h.subject_stack_after == 0:
            return (h.hand_idx, h)
        prev_stack = h.subject_stack_after
    
    # If no transition found, find first zero
    for h in log.hands:
        if h.subject_stack_after == 0:
            return (h.hand_idx, h)
    return None


def audit_busts(bot_paths: list[str], seeds: list[int], hands: int):
    busts = []
    
    for s in seeds:
        log = play_logged_match(bot_paths, subject_index=0, hands=hands, seed=s)
        # Subject's final stack
        if not log.hands:
            continue
        final = log.hands[-1].subject_stack_after if log.hands else 0
        if final > 0:
            continue
        
        # Find busting hand
        bust_info = find_bust_hand(log)
        if bust_info is None:
            continue
        bust_idx, bust_hand = bust_info
        
        category = categorize_bust(bust_hand)
        busts.append({
            "seed": s,
            "bust_hand_idx": bust_idx,
            "hand": bust_hand,
            "category": category,
            "total_hands": len(log.hands),
        })
    
    if not busts:
        print("No busts found in this sample.")
        return
    
    # Print categorization summary
    print(f"\n=== Bust audit: {len(busts)} busts across {len(seeds)} seeds ===\n")
    
    from collections import Counter
    cats = Counter(b["category"] for b in busts)
    print("Bust categories:")
    for cat, n in sorted(cats.items(), key=lambda x: -x[1]):
        print(f"  {cat:35s}: {n}")
    print()
    
    # When did the bust happen?
    print("Bust timing (which hand within match):")
    timing_buckets = {"early (0-50)": 0, "mid (51-120)": 0, "late (121-200)": 0}
    for b in busts:
        idx = b["bust_hand_idx"]
        if idx <= 50:
            timing_buckets["early (0-50)"] += 1
        elif idx <= 120:
            timing_buckets["mid (51-120)"] += 1
        else:
            timing_buckets["late (121-200)"] += 1
    for k, v in timing_buckets.items():
        print(f"  {k:20s}: {v}")
    print()
    
    # Show details for each
    print("=" * 70)
    print("Per-bust details:")
    print("=" * 70)
    for b in busts:
        h = b["hand"]
        print(f"\n--- seed={b['seed']} hand={b['bust_hand_idx']} category={b['category']} ---")
        print(f"  Hole: {h.subject_hole}  Final board: {h.final_board}")
        print(f"  Position: {_describe_position(h)}")
        print(f"  Stack: {h.subject_stack_before:,} -> 0  (delta {h.subject_delta:+,})")
        print(f"  Pot: {h.pot_total:,}")
        print(f"  Winners: {h.winners}")
        print(f"  Action sequence:")
        for a in h.actions:
            marker = " <-- subject" if a.get("seat") == h.subject_seat else ""
            print(f"    seat={a.get('seat')} {a.get('action'):12s} amount={a.get('amount', 0):>5}{marker}")


def _describe_position(hand) -> str:
    """Best-effort position label for the bust hand."""
    return f"seat {hand.subject_seat} ({hand.n_active}-handed)"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+")
    parser.add_argument("--seeds", type=int, default=100)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--seed-step", type=int, default=100)
    parser.add_argument("--hands", type=int, default=200)
    args = parser.parse_args()
    
    seeds = [args.seed_base + i * args.seed_step for i in range(args.seeds)]
    audit_busts(args.bots, seeds=seeds, hands=args.hands)


if __name__ == "__main__":
    main()