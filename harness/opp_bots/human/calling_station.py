"""Calling station: never folds postflop with any pair or draw."""
BOT_NAME = "Calling-Station"

def decide(state):
    if state["can_check"]:
        return {"action": "check"}
    return {"action": "call"}
