"""Synthesised AI-archetype-3: equity-maximaliser, polarised sizing."""
BOT_NAME = "AI-Archetype-3"

def _eq(cards, board):
    ranks_v = "23456789TJQKA"
    r1, r2 = cards[0][0], cards[1][0]
    base = 0.32 + 0.014 * (ranks_v.index(r1) + ranks_v.index(r2))
    if r1 == r2:
        base = 0.55 + 0.025 * ranks_v.index(r1)
    if cards[0][1] == cards[1][1]:
        base += 0.04
    if board:
        for b in board:
            if b[0] in (r1, r2):
                base += 0.12
            if b[1] == cards[0][1] == cards[1][1]:
                base += 0.05
    return min(base, 0.96)

def decide(state):
    eq = _eq(state["your_cards"], state.get("community_cards", []))
    pot = state["pot"]
    owed = state["amount_owed"]
    if state["street"] == "preflop":
        if eq > 0.7:
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if eq > 0.5 and owed <= pot * 0.25:
            return {"action": "call"}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}
    # Polarised postflop: small bet or pot bet
    if state["can_check"]:
        if eq > 0.75:
            return {"action": "raise", "amount": max(state["min_raise_to"], pot)}
        if eq > 0.5:
            return {"action": "raise", "amount": max(state["min_raise_to"], int(pot*0.33))}
        return {"action": "check"}
    if eq >= owed / (pot + owed):
        return {"action": "call"}
    return {"action": "fold"}
