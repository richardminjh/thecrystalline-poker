"""Trace one hand of RexFold vs Template that goes to a flop.

We want to see what RexFold does postflop after raising preflop.
"""
from __future__ import annotations
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
import importlib.util


def load(path: str):
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m.decide


rex = load("bot/bot.py")
tpl = load("fullhouse-engine/bots/template/bot.py")

shown = 0
for seed in range(1, 500):
    if shown >= 3:
        break
    eng = PokerEngine(
        hand_id=f"trace_{seed}",
        bot_ids=["RexFold", "Template"],
        dealer_seat=0,
        starting_stacks={"RexFold": STARTING_STACK, "Template": STARTING_STACK},
        seed=seed,
    )
    state = eng.start_hand()
    rex_hole = [str(c) for c in eng.players[0].hole_cards]
    tpl_hole = [str(c) for c in eng.players[1].hole_cards]
    log = []
    while state.get("type") == "action_request":
        seat = state["seat_to_act"]
        actor = "RexFold" if seat == 0 else "Template"
        decide_fn = rex if seat == 0 else tpl
        action = decide_fn(state)
        log.append((state["street"], actor, action, state.get("can_check"), state.get("amount_owed"), state.get("pot"), state.get("community_cards", [])))
        state = eng.apply_action(seat, action)

    streets_seen = set(s for s, *_ in log)
    if "flop" not in streets_seen:
        continue
    rex_was_aggressor = any(s == "preflop" and a == "RexFold" and act.get("action") in ("raise", "all_in") for s, a, act, *_ in log)
    if not rex_was_aggressor:
        continue
    shown += 1
    print(f"\n=== seed {seed}: RexFold has {rex_hole}, Template has {tpl_hole} ===")
    last_community = []
    for street, actor, action, can_check, owed, pot, community in log:
        if community != last_community:
            print(f"  --- {street} board: {community} ---")
            last_community = community
        print(f"    {actor:10s} -> {action}   (can_check={can_check}, owed={owed}, pot={pot})")
    print(f"  winners: {state.get('winners')}")
    print(f"  final stacks: {state.get('final_stacks')}")

if shown == 0:
    print("No qualifying hands found in 500 seeds!")

# Diagnose what the bot computes on the K-8-9 flop with 77 vs an aggressor
print("\n\n=== Diagnostic: 77 on K-8-9 facing 6300 into 2100 pot ===")
import importlib
dm = importlib.import_module("bot.decide")
from bot.eval.equity import equity_vs_random
from bot.blueprint.postflop import postflop_action

eq = equity_vs_random(["7h", "7c"], ["Ks", "8c", "9c"], iters=2000)
print(f"  Our equity vs random: {eq:.3f}")

# Mock state matching the trace
mock_state = {
    "hand_id": "diag",
    "street": "flop",
    "seat_to_act": 0,
    "pot": 2100,
    "community_cards": ["Ks", "8c", "9c"],
    "current_bet": 6300,
    "min_raise_to": 12600,
    "amount_owed": 6300,
    "can_check": False,
    "your_cards": ["7h", "7c"],
    "your_stack": 8950,
    "your_bet_this_street": 0,
    "players": [
        {"seat": 0, "bot_id": "RexFold", "stack": 8950, "is_active": True, "is_folded": False, "is_all_in": False, "bet_this_street": 0},
        {"seat": 1, "bot_id": "Template", "stack": 0, "is_active": True, "is_folded": False, "is_all_in": True, "bet_this_street": 6300},
    ],
    "action_log": [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "raise", "amount": 250},
        {"seat": 1, "action": "raise", "amount": 1050},
        {"seat": 0, "action": "call", "amount": 800},
        {"seat": 1, "action": "raise", "amount": 6300},
    ],
}

# What does the postflop policy say?
result = postflop_action(
    hole=["7h", "7c"],
    community=["Ks", "8c", "9c"],
    pot=2100,
    amount_owed=6300,
    your_stack=8950,
    can_check=False,
    is_aggressor=False,  # we were 3-bet, so we're NOT the aggressor
    iters=500,
)
print(f"  postflop_action says: {result}")

# What does the full decide() say?
final = dm.decide(mock_state)
print(f"  decide() final action: {final}")

print("\n\n=== Trace seed 169 with full visibility ===")
import importlib
dm_module = importlib.import_module("bot.decide")

eng = PokerEngine(
    hand_id="trace_169",
    bot_ids=["RexFold", "Template"],
    dealer_seat=0,
    starting_stacks={"RexFold": STARTING_STACK, "Template": STARTING_STACK},
    seed=169,
)
state = eng.start_hand()
hand_actions = []
while state.get("type") == "action_request":
    seat = state["seat_to_act"]
    actor_decide = rex if seat == 0 else tpl
    if seat == 0:
        # Tag the log right before the bot decides
        from bot.util.street import tag_streets, has_preflop_aggressor, facing_3bet_preflop, is_preflop_aggressor
        tagged = tag_streets(state.get("action_log", []), n_players=2)
        print(f"\n>>> RexFold to act at street={state['street']}")
        print(f"    has_preflop_aggressor: {has_preflop_aggressor(tagged)}")
        print(f"    facing_3bet_preflop:   {facing_3bet_preflop(tagged)}")
        print(f"    is_preflop_aggressor:  {is_preflop_aggressor(tagged, 0)}")
        print(f"    pot={state['pot']}, owed={state['amount_owed']}, stack={state['your_stack']}, hole={state['your_cards']}")
        action = rex(state)
        print(f"    decision: {action}")
    else:
        action = actor_decide(state)
    hand_actions.append((state["street"], "RexFold" if seat == 0 else "Template", action))
    state = eng.apply_action(seat, action)
print(f"\nresult: {state.get('winners')}, stacks: {state.get('final_stacks')}")

print("\n\n=== What does preflop_action say with 77 facing a 3-bet? ===")
from bot.blueprint.preflop import preflop_action
result_3bet = preflop_action(
    hole=["7h", "7c"],
    seat_to_act=0,
    dealer_seat=0,
    n_players=2,
    has_aggressor=True,
    facing_3bet=True,
)
print(f"  facing 3-bet: {result_3bet}")

result_open = preflop_action(
    hole=["7h", "7c"],
    seat_to_act=0,
    dealer_seat=0,
    n_players=2,
    has_aggressor=True,
    facing_3bet=False,
)
print(f"  facing open (no 3bet flag): {result_open}")

result_unopened = preflop_action(
    hole=["7h", "7c"],
    seat_to_act=0,
    dealer_seat=0,
    n_players=2,
    has_aggressor=False,
    facing_3bet=False,
)
print(f"  unopened: {result_unopened}")