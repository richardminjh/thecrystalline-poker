"""Pot-odds calculator with naive equity vs random."""
import random
BOT_NAME = "PotOdds"

PREMIUM = {("A","A"),("K","K"),("Q","Q"),("J","J"),("A","K"),("A","Q")}

def _crude_eq(cards, board):
    ranks_v = "23456789TJQKA"
    r1, r2 = cards[0][0], cards[1][0]
    if r1 == r2:
        return 0.55 + 0.03 * ranks_v.index(r1)
    base = 0.35 + 0.015 * (ranks_v.index(r1) + ranks_v.index(r2))
    if cards[0][1] == cards[1][1]:
        base += 0.04
    return min(base, 0.9)

def decide(state):
    cards = state["your_cards"]
    if state["street"] == "preflop":
        ranks = tuple(sorted([c[0] for c in cards], reverse=True))
        if ranks in PREMIUM:
            return {"action": "raise", "amount": state["min_raise_to"] * 3}
    eq = _crude_eq(cards, state.get("community_cards", []))
    pot = state["pot"]
    owed = state["amount_owed"]
    if state["can_check"]:
        if eq > 0.65 and random.random() < 0.5:
            return {"action": "raise", "amount": state["min_raise_to"]}
        return {"action": "check"}
    if owed == 0:
        return {"action": "check"}
    pot_odds = owed / (pot + owed)
    if eq >= pot_odds:
        return {"action": "call"}
    return {"action": "fold"}
