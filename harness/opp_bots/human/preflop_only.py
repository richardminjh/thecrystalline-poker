"""Preflop-only bot: plays tight preflop, folds every postflop street."""
BOT_NAME = "Preflop-Only"

PREMIUM = {("A","A"),("K","K"),("Q","Q"),("J","J"),("T","T"),("A","K"),("A","Q")}

def decide(state):
    if state["street"] != "preflop":
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}
    cards = state["your_cards"]
    ranks = tuple(sorted([c[0] for c in cards], reverse=True))
    if ranks in PREMIUM:
        return {"action": "raise", "amount": state["min_raise_to"]}
    if state["can_check"]:
        return {"action": "check"}
    if state["amount_owed"] <= state["pot"] * 0.15:
        return {"action": "call"}
    return {"action": "fold"}
