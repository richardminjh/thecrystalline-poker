"""Pluribus-Lite — blueprint preflop ranges + safe handling of aggression.

Following Brown & Sandholm 2019: a coarse blueprint policy refined by real-time
search at decision time. Plus aggression-resistant calling rules: never call
all-ins without true premium.

Patched 2026-04-25 after the trace revealed engine action_log entries don't
carry a 'street' field, so the original 'n_raises' filter returned 0 and the
bot mis-classified 4-bet pots as unopened and re-raised AQ into Aggressor's
all-ins, busting on the flip.
"""
from __future__ import annotations
import random
import eval7

BOT_NAME = "Pluribus-Lite"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]


def _hand_key(hole):
    if not hole or len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANKS.index(r1) < _RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


# Open ranges (6-max GTO leaning, position-agnostic for HU simplicity)
_BLUEPRINT_OPEN = {
    "AA","KK","QQ","JJ","TT","99","88","77","66","55","44","33","22",
    "AKs","AQs","AJs","ATs","A9s","A8s","A7s","A6s","A5s","A4s","A3s","A2s",
    "KQs","KJs","KTs","K9s","K8s","K7s","Q9s","QJs","QTs","JTs","J9s",
    "T9s","T8s","98s","87s","76s","65s","54s",
    "AKo","AQo","AJo","ATo","KQo","KJo","KTo","QJo","JTo",
}

# 3-bet for value (when facing one open)
_BLUEPRINT_3BET_VALUE = {"AA","KK","QQ","JJ","AKs","AKo"}
# 3-bet light (only as bluffs, low frequency)
_BLUEPRINT_3BET_BLUFF = {"A5s","A4s"}
_BLUEPRINT_3BET = _BLUEPRINT_3BET_VALUE | _BLUEPRINT_3BET_BLUFF

# 4-bet (facing 3-bet) — VERY tight, only nuts
_BLUEPRINT_4BET = {"AA","KK","QQ","AKs","AKo"}
# Call vs 3-bet — moderate
_BLUEPRINT_CALL_VS_3BET = {"JJ","TT","99","AQs","AQo","AJs","KQs"}
# Call vs 4-bet (5-bet shoves) — premium only, NEVER AQ
_BLUEPRINT_CALL_VS_4BET = {"AA","KK","QQ","AKs","AKo"}


def _equity(hole, board, iters):
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed)
        opp = sample[:2]
        future = list(board) + sample[2:2 + needed]
        my = eval7.evaluate([eval7.Card(c) for c in hole + future])
        their = eval7.evaluate([eval7.Card(c) for c in opp + future])
        if my < their:
            wins += 1
        elif my == their:
            wins += 0.5
    return wins / iters


def _count_preflop_raises(action_log, community_dealt):
    """Count raise/all_in actions before the flop. Engine doesn't tag actions
    with 'street' so we count actions before any flop dealing event.
    Heuristic: if the bot is asked at street=preflop, all raises in the log
    so far are preflop.
    """
    n = 0
    for a in action_log:
        if a.get("action") in ("raise", "all_in"):
            n += 1
    return n


def _depth_limited_ev(hole, board, pot, owed, stack, iters=80):
    eq = _equity(hole, board, iters=iters)
    fold_ev = 0.0
    call_ev = eq * (pot + owed) - (1 - eq) * owed
    raise_amt = max(int(pot * 0.66), owed * 2)
    opp_calls = 0.55
    raise_ev = (
        opp_calls * (eq * (pot + owed + raise_amt) - (1 - eq) * (owed + raise_amt))
        + (1 - opp_calls) * (pot + owed)
    )
    return {"fold": fold_ev, "call": call_ev, "raise": raise_ev, "eq": eq}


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
        log = state.get("action_log", [])

        if street == "preflop":
            # FIX: count all raises in the log, not those tagged "preflop"
            # (engine doesn't tag actions with street).
            n_raises = _count_preflop_raises(log, community)
            cost_ratio = owed / max(stack + my_in, 1)

            # ANTI-AGGRESSOR LAYER: if we're being asked to commit >40% stack
            # to a call/all-in scenario, premium-only.
            if owed > 0 and cost_ratio > 0.40:
                if key not in {"AA","KK","QQ","JJ","AKs","AKo"}:
                    return {"action": "fold"} if not can_check else {"action": "check"}
                # Even with premium, only call all-in if we have the right hand
                if key in _BLUEPRINT_CALL_VS_4BET:
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            # 5-bet+ situation (4-bet pot or higher) — only call with absolute nuts
            if n_raises >= 4:
                if key in _BLUEPRINT_CALL_VS_4BET:
                    if cost_ratio > 0.30:
                        # Calling all-in shove — must have AA/KK/AK
                        if key in {"AA","KK","AKs","AKo"}:
                            return {"action": "call"}
                        return {"action": "fold"} if not can_check else {"action": "check"}
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            # Facing 3-bet (n_raises == 3 means SB/BB don't count, but we
            # have BB-raise-3bet by us-3bet by them = 3 raises minus one
            # because BB doesn't count as a raise either; really it's 2)
            # The robust check: 3-bet pot has at least 2 voluntary raises
            n_voluntary_raises = sum(
                1 for a in log
                if a.get("action") in ("raise", "all_in")
            )
            if n_voluntary_raises >= 2:
                # Facing 3-bet — 4-bet only with nuts, call wider
                if cost_ratio > 0.35:
                    # Big 3-bet (likely shove) — premium only
                    if key in _BLUEPRINT_CALL_VS_4BET:
                        return {"action": "call"}
                    return {"action": "fold"} if not can_check else {"action": "check"}
                if key in _BLUEPRINT_4BET:
                    target = max(min_raise_to, int(state.get("current_bet", 100) * 2.3))
                    return _legal_raise(target, state)
                if key in _BLUEPRINT_CALL_VS_3BET and cost_ratio < 0.20:
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            # Facing one raise (open) — n_voluntary_raises == 1
            if n_voluntary_raises == 1:
                # Big open (likely shove from short stack) — premium only
                if cost_ratio > 0.40:
                    if key in {"AA","KK","QQ","JJ","AKs","AKo"}:
                        return {"action": "call"}
                    return {"action": "fold"} if not can_check else {"action": "check"}
                # Standard 3-bet with value or call wider
                if key in _BLUEPRINT_3BET_VALUE:
                    target = max(min_raise_to, int(state.get("current_bet", 100) * 3.0))
                    return _legal_raise(target, state)
                if key in _BLUEPRINT_3BET_BLUFF and random.random() < 0.4:
                    target = max(min_raise_to, int(state.get("current_bet", 100) * 3.0))
                    return _legal_raise(target, state)
                if key in _BLUEPRINT_OPEN and cost_ratio < 0.15:
                    return {"action": "call"}
                return {"action": "fold"} if not can_check else {"action": "check"}

            # Unopened
            if key in _BLUEPRINT_OPEN:
                return _legal_raise(max(min_raise_to, 250), state)
            return {"action": "check"} if can_check else {"action": "fold"}

        # ===== POSTFLOP =====
        cost_ratio = owed / max(stack + my_in, 1)

        # Anti-aggressor postflop guard: huge bet without made hand = fold
        if owed > 0 and cost_ratio > 0.45:
            iters_quick = 40
            eq_quick = _equity(hole, community, iters=iters_quick)
            if eq_quick < 0.65:
                return {"action": "fold"} if not can_check else {"action": "check"}

        iters = {"flop": 80, "turn": 60, "river": 50}.get(street, 60)
        evs = _depth_limited_ev(hole, community, pot, owed, stack, iters=iters)

        if can_check:
            check_ev = evs["eq"] * pot
            if evs["raise"] > check_ev + 50 and evs["eq"] >= 0.5:
                size = max(min_raise_to, int(pot * 0.66))
                return _legal_raise(size + my_in, state)
            return {"action": "check"}

        # Anti-aggressor: equity floor for big calls
        if cost_ratio > 0.30 and evs["eq"] < 0.6:
            return {"action": "fold"}

        best = max(("fold", "call", "raise"), key=lambda k: evs[k])
        if best == "fold":
            return {"action": "fold"}
        if best == "raise" and evs["raise"] > evs["call"] * 1.15 and evs["eq"] >= 0.55:
            size = max(min_raise_to, int((pot + owed) * 0.9) + owed + my_in)
            return _legal_raise(size, state)
        if evs["call"] > 0:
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
