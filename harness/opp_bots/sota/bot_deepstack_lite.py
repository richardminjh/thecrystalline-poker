"""DeepStack-lite — continual re-solving via per-decision EV recomputation.

DeepStack 2017's signature: at every decision, treat the current public state
as a subgame, solve it locally with depth-limited lookahead, ignore the global
strategy. Our approximation: at every decision, compute equity via deep
Monte Carlo, then evaluate each action's EV against a heuristic opponent range
that we re-derive each time from observed action history.
"""
from __future__ import annotations
import random
import eval7

BOT_NAME = "DeepStack-Lite"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]


def _equity_vs_range(hole, board, opp_hands_pool, iters=120):
    """Equity vs a *sampled* range of opponent hands (not just random)."""
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    samples = 0
    for _ in range(iters):
        if not opp_hands_pool:
            opp = random.sample(deck, 2)
        else:
            opp = random.choice(opp_hands_pool)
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
    return wins / max(samples, 1)


def _infer_opp_range(state, my_seat):
    """Re-derive opponent's likely hand pool from observed actions."""
    log = state.get("action_log", [])
    seen_aggression = sum(
        1 for a in log
        if a.get("seat") != my_seat
        and a.get("action") in ("raise", "bet", "all_in")
    )
    used = set(state["your_cards"]) | set(state.get("community_cards", []))

    # Build candidate hand pool
    pool = []
    if seen_aggression == 0:
        # Wide range — they haven't shown strength
        for r1 in _RANKS:
            for r2 in _RANKS:
                if _RANKS.index(r1) < _RANKS.index(r2):
                    continue
                for s1 in "shdc":
                    for s2 in "shdc":
                        if s1 == s2 and r1 == r2:
                            continue
                        c1, c2 = r1 + s1, r2 + s2
                        if c1 in used or c2 in used or c1 == c2:
                            continue
                        pool.append([c1, c2])
                        if len(pool) >= 200:
                            return pool
    else:
        # Tightened range — top ~20% of hands
        STRONG_RANKS = "AKQJT9"
        for r1 in STRONG_RANKS:
            for r2 in STRONG_RANKS:
                for s1 in "shdc":
                    for s2 in "shdc":
                        if s1 == s2 and r1 == r2:
                            continue
                        c1, c2 = r1 + s1, r2 + s2
                        if c1 in used or c2 in used or c1 == c2:
                            continue
                        pool.append([c1, c2])
                        if len(pool) >= 100:
                            return pool
    return pool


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
        my_seat = state["seat_to_act"]
        street = state["street"]

        # CONTINUAL RE-SOLVING: derive opponent range, then EV each action
        opp_range = _infer_opp_range(state, my_seat)
        iters = {"preflop": 60, "flop": 90, "turn": 70, "river": 55}.get(street, 60)
        eq = _equity_vs_range(hole, community, opp_range, iters=iters)

        # Hard risk control
        if owed > stack * 0.4 and eq < 0.55:
            return {"action": "fold"} if not can_check else {"action": "check"}

        # Compute EV of each action
        fold_ev = 0.0
        call_ev = eq * (pot + owed) - (1 - eq) * owed if owed > 0 else 0.0

        # Raise sizing varies by street; pick mid-pot value bet
        raise_size = max(min_raise_to - my_in, int(pot * 0.66))
        # Opponent fold-equity estimate: vs strong eq, less FE; vs weak eq, more
        fold_equity = max(0.15, 0.55 - eq * 0.5)
        # Opponent calls and we win at eq probability
        raise_ev = (
            fold_equity * (pot + owed)  # they fold
            + (1 - fold_equity) * (eq * (pot + owed + raise_size) - (1 - eq) * (owed + raise_size))
        )

        if can_check:
            # Check or value-bet?
            check_ev = eq * pot
            if raise_ev > check_ev * 1.1 and eq >= 0.45:
                return _legal_raise(int(pot * 0.66) + my_in, state)
            return {"action": "check"}

        # Choose max EV action
        evs = {"fold": fold_ev, "call": call_ev, "raise": raise_ev}
        best = max(evs, key=evs.get)
        if best == "fold":
            return {"action": "fold"}
        if best == "raise" and raise_ev > call_ev * 1.15 and eq >= 0.50:
            size = int((pot + owed) * 0.85) + owed + my_in
            return _legal_raise(size, state)
        if call_ev > 0:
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
