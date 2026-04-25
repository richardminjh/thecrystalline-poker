"""DecisionHoldem-lite — Zhou et al 2022 style safe depth-limited solving.

Compared to DeepStack-lite, the distinguishing feature: consider MULTIPLE
opponent ranges (not just one) at off-tree nodes, then choose the action
that's best in worst-case to reduce exploitability.
"""
from __future__ import annotations
import random
import eval7

BOT_NAME = "DecisionHoldem-Lite"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]


def _equity_vs_range_set(hole, board, opp_ranges, iters=80):
    """Compute equity against MULTIPLE candidate opponent ranges. Returns list."""
    eqs = []
    for opp_pool in opp_ranges:
        used = set(hole) | set(board)
        deck = [c for c in _FULL_DECK if c not in used]
        needed = 5 - len(board)
        wins = 0.0
        samples = 0
        for _ in range(iters):
            if not opp_pool:
                opp = random.sample(deck, 2)
            else:
                opp = random.choice(opp_pool)
                if opp[0] in used or opp[1] in used:
                    continue
            future_pool = [c for c in deck if c not in opp]
            if needed > 0:
                future_board = list(board) + random.sample(future_pool, needed)
            else:
                future_board = list(board)
            my = eval7.evaluate([eval7.Card(c) for c in hole + future_board])
            their = eval7.evaluate([eval7.Card(c) for c in opp + future_board])
            if my < their:
                wins += 1
            elif my == their:
                wins += 0.5
            samples += 1
        eqs.append(wins / max(samples, 1))
    return eqs


def _build_ranges(used):
    """Return 3 candidate opponent ranges: tight / standard / loose."""
    deck = [c for c in _FULL_DECK if c not in used]

    def make(rank_pool):
        out = []
        for r1 in rank_pool:
            for r2 in rank_pool:
                for s1 in "shdc":
                    for s2 in "shdc":
                        if s1 == s2 and r1 == r2:
                            continue
                        c1, c2 = r1 + s1, r2 + s2
                        if c1 in used or c2 in used or c1 == c2:
                            continue
                        out.append([c1, c2])
                        if len(out) >= 80:
                            return out
        return out

    tight = make("AKQJ")
    standard = make("AKQJT9")
    loose = make("AKQJT98765")
    return [tight, standard, loose]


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

        # Build 3 candidate opp ranges; equity vs each
        used = set(hole) | set(community)
        ranges = _build_ranges(used)
        iters = {"preflop": 50, "flop": 70, "turn": 55, "river": 45}.get(street, 50)
        eqs = _equity_vs_range_set(hole, community, ranges, iters=iters)
        eq_min = min(eqs)
        eq_avg = sum(eqs) / len(eqs)
        # SAFE: act on the min equity (worst-case opponent range)
        eq_safe = eq_min * 0.7 + eq_avg * 0.3

        # Hard risk control
        if owed > stack * 0.35 and eq_safe < 0.55:
            return {"action": "fold"} if not can_check else {"action": "check"}

        pot_odds = owed / (pot + owed) if owed > 0 else 0.0

        if can_check:
            if eq_safe >= 0.55:
                size = int(pot * 0.6)
                return _legal_raise(size + my_in, state)
            return {"action": "check"}

        # Facing a bet — call/raise/fold based on safe equity
        if eq_safe >= pot_odds + 0.18 and eq_safe >= 0.55:
            size = int((pot + owed) * 0.85) + owed + my_in
            return _legal_raise(size, state)
        if eq_safe >= pot_odds:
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
