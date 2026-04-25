"""Random-legal sanity bot: uniformly random legal action."""
import random
BOT_NAME = "Random"

def decide(state):
    options = []
    if state["can_check"]:
        options.append({"action": "check"})
    options.append({"action": "fold"})
    if state["amount_owed"] > 0:
        options.append({"action": "call"})
    options.append({"action": "raise", "amount": state["min_raise_to"]})
    return random.choice(options)
