"""Human-coded with bug: overcalls anything <50% of pot."""
BOT_NAME = "BuggyOvercaller"

def decide(state):
    if state["street"] == "preflop":
        ranks = [c[0] for c in state["your_cards"]]
        if ranks[0] == ranks[1] or ("A" in ranks):
            return {"action": "raise", "amount": state["min_raise_to"] * 2}
    if state["can_check"]:
        return {"action": "check"}
    # Bug: always calls if cost <50% pot, regardless of hand
    if state["amount_owed"] < state["pot"] * 0.5:
        return {"action": "call"}
    return {"action": "fold"}
