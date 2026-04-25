"""Sklansky-group hand selector. Common human-coded archetype."""
BOT_NAME = "Sklansky"

# Group 1-4 = playable
GROUP_1 = {("A","A"),("K","K"),("Q","Q"),("J","J"),("A","K")}
GROUP_2 = {("T","T"),("A","Q"),("A","J"),("K","Q")}
GROUP_3 = {("9","9"),("A","T"),("K","J"),("Q","J"),("J","T")}
PLAYABLE = GROUP_1 | GROUP_2 | GROUP_3

def decide(state):
    if state["street"] == "preflop":
        ranks = tuple(sorted([c[0] for c in state["your_cards"]], reverse=True))
        if ranks in GROUP_1:
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if ranks in GROUP_2:
            return {"action": "raise", "amount": state["min_raise_to"] * 2}
        if ranks in GROUP_3 and state["amount_owed"] <= state["pot"] * 0.2:
            return {"action": "call"}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}
    # Postflop: cbet pattern
    if state["can_check"]:
        if state["pot"] > 200:
            return {"action": "raise", "amount": int(state["pot"] * 0.66) + state["min_raise_to"]}
        return {"action": "check"}
    if state["amount_owed"] <= state["pot"] * 0.3:
        return {"action": "call"}
    return {"action": "fold"}
