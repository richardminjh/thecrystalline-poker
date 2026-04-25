"""Single-match 6-max trace. Prints every action bot2 takes."""
from __future__ import annotations

import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK


def load(path):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.decide


bot_paths = [
    ("RexFold-v2", "bot2/bot.py"),
    ("Shark", "fullhouse-engine/bots/shark/bot.py"),
    ("Aggressor", "fullhouse-engine/bots/aggressor/bot.py"),
    ("Math", "fullhouse-engine/bots/mathematician/bot.py"),
    ("Template", "fullhouse-engine/bots/template/bot.py"),
    ("RefBot2", "fullhouse-engine/bots/ref_bot_2/bot.py"),
]
names = [n for n, _ in bot_paths]
decides = [load(p) for _, p in bot_paths]
SEED = 42

stacks = {n: STARTING_STACK for n in names}
dealer = 0

# Trace just the first 10 hands
TRACE_HANDS = 10

for hand_idx in range(TRACE_HANDS):
    alive = [n for n in names if stacks[n] > 0]
    if len(alive) < 2:
        break
    engine = PokerEngine(
        hand_id=f"h{hand_idx:04d}",
        bot_ids=alive,
        dealer_seat=dealer % len(alive),
        starting_stacks={n: stacks[n] for n in alive},
        seed=SEED + hand_idx,
    )
    state = engine.start_hand()

    # Find RexFold's hole cards
    rex_seat = alive.index("RexFold-v2") if "RexFold-v2" in alive else None
    if rex_seat is None:
        print(f"\n=== hand {hand_idx}: RexFold busted, skipping ===")
        continue
    rex_hole = [str(c) for c in engine.players[rex_seat].hole_cards]

    # Compute what position RexFold is in
    n = len(alive)
    rel = (rex_seat - (dealer % n)) % n
    position_table = {
        2: ["SB", "BB"],
        3: ["BTN", "SB", "BB"],
        4: ["BTN", "SB", "BB", "CO"],
        5: ["BTN", "SB", "BB", "UTG", "CO"],
        6: ["BTN", "SB", "BB", "UTG", "MP", "CO"],
    }
    rex_pos = position_table.get(n, ["?"])[rel] if rel < len(position_table.get(n, [])) else "?"

    print(f"\n=== hand {hand_idx}: {n}-handed, RexFold at seat {rex_seat} ({rex_pos}), hole={rex_hole}, stack={stacks['RexFold-v2']} ===")

    while state.get("type") == "action_request":
        seat = state["seat_to_act"]
        actor = alive[seat]
        decide_idx = names.index(actor)
        action = decides[decide_idx](state)
        if actor == "RexFold-v2":
            print(f"   RexFold ({rex_pos}, owed={state['amount_owed']}, pot={state['pot']}, can_check={state['can_check']}) -> {action}")
        else:
            print(f"   {actor:8s} -> {action}")
        state = engine.apply_action(seat, action)

    # Update stacks
    if "final_stacks" in state:
        for n, s in state["final_stacks"].items():
            stacks[n] = s
    winner_str = ", ".join(w["bot_id"] for w in state.get("winners", []))
    print(f"   Result: winner={winner_str}, stacks: {dict(sorted(stacks.items(), key=lambda x: -x[1]))}")

    dealer += 1

print("\n--- final stacks ---")
for n, s in sorted(stacks.items(), key=lambda x: -x[1]):
    print(f"  {n}: {s}")