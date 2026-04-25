"""GTO-purist: tight ranges, balanced bluff freq, no opponent modeling.

Functions as 'serious bot' analogue for bracket-mode self-test.
"""
import random
BOT_NAME = "GTO-Purist"

OPEN = {("A","A"),("K","K"),("Q","Q"),("J","J"),("T","T"),("9","9"),("8","8"),("7","7"),
        ("A","K"),("A","Q"),("A","J"),("A","T"),("K","Q"),("K","J"),("Q","J"),("J","T")}

def decide(state):
    cards = state["your_cards"]
    ranks = tuple(sorted([c[0] for c in cards], reverse=True))
    pot = state["pot"]; owed = state["amount_owed"]
    suited = cards[0][1] == cards[1][1]

    if state["street"] == "preflop":
        if ranks in OPEN or (suited and ranks[0] in "AK"):
            return {"action": "raise", "amount": int(state["min_raise_to"] * 2.5)}
        if state["can_check"]:
            return {"action": "check"}
        if owed <= pot * 0.15:
            return {"action": "call"}
        return {"action": "fold"}

    # Postflop: balanced — bet 50% pot at 60% freq when can_check
    if state["can_check"]:
        if random.random() < 0.6:
            return {"action": "raise", "amount": max(state["min_raise_to"], int(pot*0.5))}
        return {"action": "check"}
    if owed <= pot * 0.4:
        return {"action": "call"}
    return {"action": "fold"}
