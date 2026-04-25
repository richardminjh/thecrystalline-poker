"""Nit: only top 8% of hands, no bluffs."""
BOT_NAME = "Nit"

TOP = {("A","A"),("K","K"),("Q","Q"),("J","J"),("T","T"),("9","9"),
       ("A","K"),("A","Q"),("A","J"),("K","Q")}

def decide(state):
    if state["street"] == "preflop":
        cards = state["your_cards"]
        ranks = tuple(sorted([c[0] for c in cards], reverse=True))
        if ranks in TOP:
            return {"action": "raise", "amount": state["min_raise_to"]}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}
    # Postflop: bet/call only with tight equity
    if state["can_check"]:
        return {"action": "check"}
    return {"action": "fold"}
