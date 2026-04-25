"""Maniac: 3-bets and barrels every street."""
import random
BOT_NAME = "Maniac"

def decide(state):
    stack = state["your_stack"]
    if random.random() < 0.6:
        target = min(state["min_raise_to"] * random.randint(2, 4), stack + state.get("your_bet_this_street",0))
        target = max(target, state["min_raise_to"])
        return {"action": "raise", "amount": target}
    if state["can_check"]:
        return {"action": "check"}
    return {"action": "call"}
