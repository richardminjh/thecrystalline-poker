"""Synthesised AI-archetype-1: mechanical π·pot bets, 100% cbet, never check-raises.

This is what generic LLM-style outputs commonly produce when asked to write a poker bot.
"""
import math
BOT_NAME = "AI-Archetype-1"

PI = math.pi  # used for "smart" sizing

def _strength(cards, board):
    ranks_v = "23456789TJQKA"
    r1, r2 = cards[0][0], cards[1][0]
    if r1 == r2:
        return 0.55 + 0.025 * ranks_v.index(r1)
    base = 0.30 + 0.018 * (ranks_v.index(r1) + ranks_v.index(r2))
    if cards[0][1] == cards[1][1]:
        base += 0.05
    # Postflop: bonus if any board card matches our rank
    if board:
        for b in board:
            if b[0] in (r1, r2):
                base += 0.15
    return min(base, 0.95)

def decide(state):
    s = _strength(state["your_cards"], state.get("community_cards", []))
    pot = state["pot"]
    owed = state["amount_owed"]
    stack = state["your_stack"]

    if state["street"] == "preflop":
        if s > 0.65:
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
        if s > 0.45 and owed <= pot * 0.3:
            return {"action": "call"}
        if state["can_check"]:
            return {"action": "check"}
        return {"action": "fold"}

    # Postflop: π/4 ≈ 0.785 of pot bet (very LLM-distinctive)
    if state["can_check"]:
        if s > 0.55:
            target = int(pot * (PI / 4))
            target = max(target, state["min_raise_to"])
            return {"action": "raise", "amount": target}
        return {"action": "check"}
    pot_odds = owed / (pot + owed)
    if s >= pot_odds:
        return {"action": "call"}
    return {"action": "fold"}
