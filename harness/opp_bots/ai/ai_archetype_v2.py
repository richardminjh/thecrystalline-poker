"""Synthesised AI-archetype-2: bet 0.66·pot every time, fold to 3-bet."""
BOT_NAME = "AI-Archetype-2"

GOOD = {"A","K","Q","J","T"}

def _good(cards):
    ranks = [c[0] for c in cards]
    return ranks[0] == ranks[1] or all(r in GOOD for r in ranks)

def decide(state):
    pot = state["pot"]
    owed = state["amount_owed"]
    log = state.get("action_log", [])
    raises = sum(1 for a in log if a.get("street")=="preflop" and a.get("action")=="raise")

    if state["street"] == "preflop":
        if _good(state["your_cards"]):
            if raises >= 2:
                # Fold to 3-bet: signature LLM tell
                if state["can_check"]:
                    return {"action": "check"}
                return {"action": "fold"}
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}

    # Mechanical 0.66 pot c-bet
    if state["can_check"]:
        target = int(pot * 0.66)
        target = max(target, state["min_raise_to"])
        return {"action": "raise", "amount": target}
    if owed <= pot * 0.5 and _good(state["your_cards"]):
        return {"action": "call"}
    return {"action": "fold"}
