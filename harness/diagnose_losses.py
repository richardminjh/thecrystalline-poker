"""Find the biggest-impact hands in a sweep and print decision traces.

Usage:
  python harness/diagnose_losses.py bot2/bot.py opp1.py opp2.py ... --seeds 20

Prints:
  - Top 5 biggest losses (worst hands for subject)
  - Top 5 biggest wins (best hands for subject)
  - Decision-by-decision trace for each
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from harness.match_log import play_logged_match, MatchLog, HandRecord, _load_bot


def replay_hand_with_trace(
    bot_paths: list[str],
    bot_ids: list[str],
    seed: int,
    hand_idx: int,
    starting_stacks: dict[str, int],
    dealer_seat: int,
    subject_id: str,
):
    """Replay a single hand printing each decision."""
    decides = []
    for p in bot_paths:
        d, _ = _load_bot(p)
        decides.append(d)

    decide_by_id = dict(zip(bot_ids, decides))
    alive = [bid for bid in bot_ids if starting_stacks.get(bid, 0) > 0]
    if subject_id not in alive:
        print(f"  (subject {subject_id} not alive at hand {hand_idx})")
        return

    engine = PokerEngine(
        hand_id=f"h{hand_idx:05d}",
        bot_ids=alive,
        dealer_seat=dealer_seat % len(alive),
        starting_stacks={bid: starting_stacks[bid] for bid in alive},
        seed=seed + hand_idx,
    )
    state = engine.start_hand()
    subject_seat = alive.index(subject_id)
    subject_hole = [str(c) for c in engine.players[subject_seat].hole_cards]

    print(f"  subject={subject_id}, seat={subject_seat}, hole={subject_hole}")
    print(f"  alive={alive}, dealer={dealer_seat % len(alive)}")
    print(f"  starting stacks: {starting_stacks}")

    steps = 0
    while state.get("type") == "action_request" and steps < 200:
        seat = state["seat_to_act"]
        actor_id = alive[seat]
        action = decide_by_id[actor_id](state)
        marker = "  <-- subject" if actor_id == subject_id else ""
        print(f"    [{state['street']:7s}] seat={seat} {actor_id:15s} "
              f"pot={state['pot']:>5} owed={state['amount_owed']:>4} -> {action}{marker}")
        if state["community_cards"] != getattr(replay_hand_with_trace, "_last_board", None):
            board = state["community_cards"]
            if board:
                print(f"        board: {board}")
        state = engine.apply_action(seat, action)
        steps += 1

    print(f"  result: winners={state.get('winners')}")
    print(f"  final stacks: {state.get('final_stacks')}")


def diagnose(
    bot_paths: list[str],
    seeds: list[int],
    hands: int,
    n_top: int = 5,
    subject_index: int = 0,
):
    """Find biggest losses and wins across the sweep, print traces."""
    print(f"=== Running sweep: {len(seeds)} seeds × {hands} hands ===")
    all_hands: list[tuple[MatchLog, HandRecord]] = []
    logs: list[MatchLog] = []
    for s in seeds:
        log = play_logged_match(bot_paths, subject_index=subject_index, hands=hands, seed=s)
        logs.append(log)
        for h in log.hands:
            all_hands.append((log, h))

    if not all_hands:
        print("No hands recorded.")
        return

    by_loss = sorted(all_hands, key=lambda x: x[1].subject_delta)[:n_top]
    by_win = sorted(all_hands, key=lambda x: -x[1].subject_delta)[:n_top]

    print(f"\nTotal hands recorded: {len(all_hands)}")
    print(f"Subject deltas summed: {sum(h.subject_delta for _, h in all_hands):+,}")

    print(f"\n\n========== TOP {n_top} BIGGEST LOSSES ==========")
    for log, h in by_loss:
        _print_hand(log, h, kind="LOSS")

    print(f"\n\n========== TOP {n_top} BIGGEST WINS ==========")
    for log, h in by_win:
        _print_hand(log, h, kind="WIN")


def _print_hand(log: MatchLog, h: HandRecord, kind: str):
    print(f"\n--- {kind}: seed={log.seed} hand={h.hand_idx} delta={h.subject_delta:+,} ---")
    print(f"  Position: {h.subject_position} ({h.n_active}-handed)")
    print(f"  Hole: {h.subject_hole}, Final board: {h.final_board}")
    print(f"  Stack: {h.subject_stack_before:,} -> {h.subject_stack_after:,}")
    print(f"  Pot: {h.pot_total:,}, saw_flop={h.saw_flop}, saw_showdown={h.saw_showdown}")
    print(f"  Winners: {h.winners}")
    print(f"  Action sequence:")
    for a in h.actions:
        marker = "  <-- subject" if a.get("seat") == h.subject_seat else ""
        print(f"    seat={a.get('seat')} {a.get('action'):12s} amount={a.get('amount', 0):>5}{marker}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+", help="Bot paths (subject = first)")
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--hands", type=int, default=200)
    parser.add_argument("--n-top", type=int, default=5)
    args = parser.parse_args()

    seeds = [args.seed_base + i * 100 for i in range(args.seeds)]
    diagnose(args.bots, seeds=seeds, hands=args.hands, n_top=args.n_top)


if __name__ == "__main__":
    main()