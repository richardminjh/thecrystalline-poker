"""Hybrid: AI-archetype-2 base with one human patch (don't fold to 3-bet with KK+)."""
BOT_NAME = "Hybrid-V1"

GOOD = {"A","K","Q","J","T"}
PREMIUM = {("A","A"),("K","K"),("Q","Q"),("A","K")}

def _good(cards):
    ranks = [c[0] for c in cards]
    return ranks[0] == ranks[1] or all(r in GOOD for r in ranks)

def decide(state):
    pot = state["pot"]
    owed = state["amount_owed"]
    log = state.get("action_log", [])
    raises = sum(1 for a in log if a.get("street")=="preflop" and a.get("action")=="raise")
    cards = state["your_cards"]
    ranks = tuple(sorted([c[0] for c in cards], reverse=True))

    if state["street"] == "preflop":
        if ranks in PREMIUM:
            # Human patch: 4-bet with premium
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if _good(cards):
            if raises >= 2:
                if state["can_check"]:
                    return {"action": "check"}
                return {"action": "fold"}
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}

    if state["can_check"]:
        target = int(pot * 0.66)
        target = max(target, state["min_raise_to"])
        return {"action": "raise", "amount": target}
    if owed <= pot * 0.5 and _good(cards):
        return {"action": "call"}
    return {"action": "fold"}
