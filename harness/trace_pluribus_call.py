"""Why did Pluribus 4-bet AQo on hand 0 of seed 9042?"""
import sys
sys.path.insert(0, "."); sys.path.insert(0, "fullhouse-engine")
from engine.game import PokerEngine, STARTING_STACK
import importlib.util


def load(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.decide


a_decide = load("fullhouse-engine/bots/aggressor/bot.py", "agg")

eng = PokerEngine(hand_id="t", bot_ids=["pluribus", "aggressor"], dealer_seat=0,
                  starting_stacks={"pluribus": STARTING_STACK, "aggressor": STARTING_STACK}, seed=9042)
st = eng.start_hand()
print(f"Plr hole: {[str(c) for c in eng.players[0].hole_cards]}")
print(f"Initial action log: {st['action_log']}")
print()

# Step 1: Pluribus opens
from harness.opp_bots.sota import bot_pluribus_lite as plr
print(f"=== Step 1 (Pluribus to act) ===")
print(f"  action_log: {st['action_log']}")
n_raises = sum(1 for a in st["action_log"]
                if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"))
print(f"  n_raises = {n_raises}")
print(f"  amount_owed/stack = {st['amount_owed']}/{st['your_stack']} = {st['amount_owed']/st['your_stack']:.3f}")
act = plr.decide(st)
print(f"  decision: {act}")
st = eng.apply_action(0, act)

print()
print(f"=== Step 2 (Aggressor) ===")
act = a_decide(st)
print(f"  decision: {act}")
st = eng.apply_action(1, act)

print()
print(f"=== Step 3 (Pluribus to act) ===")
print(f"  action_log: {[(a.get('seat'),a.get('action'),a.get('amount'),a.get('street')) for a in st['action_log']]}")
n_raises = sum(1 for a in st["action_log"]
                if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"))
print(f"  n_raises = {n_raises}")
print(f"  amount_owed={st['amount_owed']} stack={st['your_stack']} ratio={st['amount_owed']/st['your_stack']:.3f}")
print(f"  AQo in BLUEPRINT_3BET: {'AQo' in plr._BLUEPRINT_3BET}")
print(f"  AQo in BLUEPRINT_OPEN: {'AQo' in plr._BLUEPRINT_OPEN}")
print(f"  owed < stack*0.15? {st['amount_owed']} < {st['your_stack']*0.15:.0f} = {st['amount_owed'] < st['your_stack']*0.15}")
act = plr.decide(st)
print(f"  decision: {act}")
