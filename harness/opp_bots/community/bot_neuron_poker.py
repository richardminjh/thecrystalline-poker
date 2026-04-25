"""neuron_poker style bot — dickreuter/neuron_poker archetype.

Heuristic baseline + numpy MC equity. Plays a TAG style with looser postflop
calling, simulating a community-tier serious bot but without RL training.
"""
from __future__ import annotations
import random
import eval7

BOT_NAME = "Neuron-Poker"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]


def _hand_key(hole):
    if len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANKS.index(r1) < _RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


def _equity(hole, board, iters=80):
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed)
        future = list(board) + sample[2:2 + needed]
        my = eval7.evaluate([eval7.Card(c) for c in hole + future])
        their = eval7.evaluate([eval7.Card(c) for c in sample[:2] + future])
        if my < their:
            wins += 1
        elif my == their:
            wins += 0.5
    return wins / iters


_OPEN = {"AA","KK","QQ","JJ","TT","99","88","77","66","55",
         "AKs","AQs","AJs","ATs","A9s","A8s","KQs","KJs","KTs","QJs","QTs","JTs","T9s","98s","87s",
         "AKo","AQo","AJo","KQo"}


def decide(state):
    try:
        hole = state["your_cards"]
        community = state.get("community_cards", [])
        pot = state["pot"]
        owed = state["amount_owed"]
        stack = state["your_stack"]
        my_in = state.get("your_bet_this_street", 0)
        can_check = state["can_check"]
        min_raise_to = state["min_raise_to"]
        street = state["street"]
        key = _hand_key(hole)

        if street == "preflop":
            log = state.get("action_log", [])
            n_raises = sum(1 for a in log
                            if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"))
            if n_raises >= 2:
                if key in {"AA","KK","QQ","JJ","AKs","AKo"}:
                    return _legal_raise(max(min_raise_to, int(state.get("current_bet", 100) * 2.5)), state)
                if owed < stack * 0.18 and key in {"TT","99","AQs","AQo","AJs"}:
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            if n_raises == 1:
                if key in {"AA","KK","QQ","JJ","AKs","AKo","AQs"}:
                    return _legal_raise(max(min_raise_to, int(state.get("current_bet", 100) * 3.0)), state)
                if key in _OPEN and owed < stack * 0.12:
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            if key in _OPEN:
                return _legal_raise(max(min_raise_to, 220), state)
            return {"action": "check"} if can_check else {"action": "fold"}

        # Postflop
        iters = {"flop": 80, "turn": 60, "river": 50}.get(street, 60)
        eq = _equity(hole, community, iters=iters)
        pot_odds = owed / (pot + owed) if owed > 0 else 0.0

        if owed > stack * 0.5 and eq < 0.55:
            return {"action": "fold"} if not can_check else {"action": "check"}

        if can_check:
            if eq >= 0.6:
                return _legal_raise(int(pot * 0.66) + my_in, state)
            if eq >= 0.45 and random.random() < 0.35:
                return _legal_raise(int(pot * 0.5) + my_in, state)
            return {"action": "check"}

        if eq >= pot_odds + 0.20 and eq >= 0.6:
            size = int((pot + owed) * 0.9) + owed + my_in
            return _legal_raise(size, state)
        if eq >= pot_odds * 0.95:
            return {"action": "call"}
        return {"action": "fold"}

    except BaseException:
        return _safe_fallback(state)


def _legal_raise(amount, state):
    stack = state["your_stack"]
    my_in = state.get("your_bet_this_street", 0)
    min_total = state["min_raise_to"]
    max_total = stack + my_in
    if amount >= max_total:
        return {"action": "all_in"}
    if amount < min_total:
        amount = min_total
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": int(amount)}


def _safe_fallback(state):
    if isinstance(state, dict) and state.get("can_check"):
        return {"action": "check"}
    return {"action": "fold"}
