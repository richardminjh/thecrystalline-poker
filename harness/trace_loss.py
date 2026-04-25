"""Trace a Pluribus-Lite loss vs Aggressor. Diagnose what call is bleeding stack."""
import sys
sys.path.insert(0, "."); sys.path.insert(0, "fullhouse-engine")
from engine.game import PokerEngine, STARTING_STACK
import importlib.util


def load(path, alias):
    spec = importlib.util.spec_from_file_location(alias, path)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m.decide


p_decide = load("harness/opp_bots/sota/bot_pluribus_lite.py", "plr")
a_decide = load("fullhouse-engine/bots/aggressor/bot.py", "agg")

for seed in [9042, 4042, 1042]:
    print(f"\n=== seed {seed} — Pluribus losing matches ===")
    stacks = {"pluribus": STARTING_STACK, "aggressor": STARTING_STACK}
    for hand_idx in range(40):
        if min(stacks.values()) <= 0:
            break
        eng = PokerEngine(
            hand_id=f"h{hand_idx}",
            bot_ids=["pluribus", "aggressor"],
            dealer_seat=hand_idx % 2,
            starting_stacks=dict(stacks),
            seed=seed + hand_idx,
        )
        st = eng.start_hand()
        plr_hole = [str(c) for c in eng.players[0].hole_cards]
        agg_hole = [str(c) for c in eng.players[1].hole_cards]
        print(f"\n  hand {hand_idx}: Plr={plr_hole} Agg={agg_hole} stacks={stacks}")
        step = 0
        while st.get("type") == "action_request":
            step += 1
            seat = st["seat_to_act"]
            actor = "Pluribus" if seat == 0 else "Aggressor"
            decide = p_decide if seat == 0 else a_decide
            act = decide(st)
            owed = st["amount_owed"]
            mystack = st["your_stack"]
            mybet = st.get("your_bet_this_street", 0)
            ratio = owed / max(mystack + mybet, 1)
            print(
                f"    {step}. {actor:<10} street={st['street']:<7} pot={st['pot']:>5} "
                f"stack={mystack:>5} owed={owed:>5} owed/stack={ratio:.2f} "
                f"-> {act}"
            )
            st = eng.apply_action(seat, act)
        if "final_stacks" in st:
            for k, v in st["final_stacks"].items():
                stacks[k] = v
        community = [str(c) for c in eng.community_cards]
        print(f"    community: {community}, winners: {st.get('winners', '?')}")
