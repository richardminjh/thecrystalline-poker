"""G5 champion-style Fullhouse adapter.

Inspired by the public G5 ACPC champion repo, but implemented here as original
Fullhouse-compatible code. The style is conservative six-player NLHE: infer a
few plausible villain ranges, value robust equity, and avoid fragile stack-offs.
"""
from __future__ import annotations

import random

import eval7

BOT_NAME = "G5-Champion-Style"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]

_OPEN = {
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77",
    "AKs", "AQs", "AJs", "ATs", "KQs", "KJs", "QJs", "JTs", "T9s",
    "AKo", "AQo", "KQo",
}
_VALUE_3BET = {"AA", "KK", "QQ", "JJ", "AKs", "AKo"}
_DEFEND = _OPEN | {"66", "55", "A9s", "A8s", "KTs", "QTs", "J9s", "T8s", "98s", "AJo", "KJo"}


def decide(game_state: dict) -> dict:
    try:
        state = game_state
        hole = state["your_cards"]
        board = state.get("community_cards", [])
        street = state["street"]
        owed = int(state.get("amount_owed", 0))
        pot = max(1, int(state.get("pot", 0)))
        stack = max(0, int(state.get("your_stack", 0)))
        can_check = bool(state.get("can_check", False))
        my_in = int(state.get("your_bet_this_street", 0))

        if street == "preflop":
            return _preflop(state, hole)

        pressure = _street_pressure(state)
        eq_tight, eq_std, eq_loose = _equities(hole, board, pressure)
        robust_eq = min(eq_tight, eq_std) * 0.55 + eq_loose * 0.20 + max(eq_tight, eq_std) * 0.25
        pot_odds = owed / (pot + owed) if owed > 0 else 0.0
        stack_pressure = owed / max(stack + owed, 1)

        if can_check:
            if robust_eq >= 0.72:
                return _raise_total(state, my_in + int(pot * 0.82))
            if robust_eq >= 0.59 and pressure <= 1:
                return _raise_total(state, my_in + int(pot * 0.55))
            if robust_eq <= 0.34 and random.random() < 0.08:
                return _raise_total(state, my_in + int(pot * 0.42))
            return {"action": "check"}

        if stack_pressure > 0.32 and robust_eq < 0.64:
            return {"action": "fold"}
        if robust_eq >= pot_odds + 0.24 and robust_eq >= 0.64:
            return _raise_total(state, my_in + owed + int((pot + owed) * 0.78))
        if robust_eq + _implied_draw_bonus(hole, board) >= pot_odds + 0.03:
            return {"action": "call"}
        return {"action": "fold"}
    except BaseException:
        return _safe_fallback(game_state)


def _preflop(state: dict, hole: list[str]) -> dict:
    key = _hand_key(hole)
    owed = int(state.get("amount_owed", 0))
    stack = max(1, int(state.get("your_stack", 0)))
    current_bet = max(100, int(state.get("current_bet", 100)))
    raises = _preflop_raises(state)

    if raises >= 2:
        if key in {"AA", "KK", "QQ", "AKs"}:
            return _raise_total(state, int(current_bet * 2.25))
        if key in {"JJ", "TT", "AKo", "AQs"} and owed <= stack * 0.11:
            return {"action": "call"}
        return {"action": "check"} if state.get("can_check") else {"action": "fold"}
    if raises == 1:
        if key in _VALUE_3BET:
            return _raise_total(state, int(current_bet * 3.1))
        if key in _DEFEND and owed <= stack * 0.075:
            return {"action": "call"}
        return {"action": "check"} if state.get("can_check") else {"action": "fold"}
    if key in _OPEN:
        size = 300 if _active_players(state) <= 3 else 250
        return _raise_total(state, size)
    return {"action": "check"} if state.get("can_check") else {"action": "fold"}


def _equities(hole: list[str], board: list[str], pressure: int) -> tuple[float, float, float]:
    used = set(hole) | set(board)
    ranges = (
        _range_combos(used, "AKQJT9", suited_bias=True, limit=80),
        _range_combos(used, "AKQJT987", suited_bias=True, limit=100),
        _range_combos(used, "AKQJT987654", suited_bias=False, limit=120),
    )
    iters = 48 if len(board) <= 3 else 36
    if pressure >= 2:
        ranges = (ranges[0], ranges[0] + ranges[1][:30], ranges[1])
    return tuple(_equity_vs_pool(hole, board, pool, iters) for pool in ranges)


def _equity_vs_pool(hole: list[str], board: list[str], pool: list[list[str]], iters: int) -> float:
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    samples = 0
    for _ in range(iters):
        opp = random.choice(pool) if pool else random.sample(deck, 2)
        if opp[0] in used or opp[1] in used:
            continue
        runout_pool = [c for c in deck if c not in opp]
        runout = random.sample(runout_pool, needed) if needed > 0 else []
        final_board = board + runout
        mine = eval7.evaluate([eval7.Card(c) for c in hole + final_board])
        theirs = eval7.evaluate([eval7.Card(c) for c in opp + final_board])
        wins += 1.0 if mine < theirs else 0.5 if mine == theirs else 0.0
        samples += 1
    return wins / max(samples, 1)


def _range_combos(used: set[str], ranks: str, suited_bias: bool, limit: int) -> list[list[str]]:
    out: list[list[str]] = []
    for i, r1 in enumerate(reversed(ranks)):
        for r2 in reversed(ranks[i:]):
            for s1 in "shdc":
                for s2 in "shdc":
                    if r1 == r2 and s1 == s2:
                        continue
                    if suited_bias and r1 != r2 and s1 != s2 and random.random() < 0.65:
                        continue
                    c1, c2 = r1 + s1, r2 + s2
                    if c1 == c2 or c1 in used or c2 in used:
                        continue
                    out.append([c1, c2])
                    if len(out) >= limit:
                        return out
    return out


def _hand_key(hole: list[str]) -> str:
    if len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANKS.index(r1) < _RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


def _street_pressure(state: dict) -> int:
    street = state.get("street")
    return sum(
        1 for action in state.get("action_log", [])
        if action.get("street") == street and action.get("action") in ("raise", "bet", "all_in")
    )


def _preflop_raises(state: dict) -> int:
    return sum(
        1 for action in state.get("action_log", [])
        if action.get("street") == "preflop" and action.get("action") in ("raise", "all_in")
    )


def _active_players(state: dict) -> int:
    return sum(1 for p in state.get("players", []) if not p.get("is_folded") and p.get("stack", 0) >= 0) or 2


def _implied_draw_bonus(hole: list[str], board: list[str]) -> float:
    cards = hole + board
    suits = [c[1] for c in cards]
    ranks = sorted({_RANKS.index(c[0]) for c in cards})
    flush_bonus = 0.04 if any(suits.count(s) >= 4 for s in "shdc") else 0.0
    straight_bonus = 0.0
    for start in range(9):
        if len(set(range(start, start + 5)) & set(ranks)) >= 4:
            straight_bonus = 0.035
            break
    return flush_bonus + straight_bonus


def _raise_total(state: dict, amount: int) -> dict:
    stack = max(0, int(state.get("your_stack", 0)))
    my_in = int(state.get("your_bet_this_street", 0))
    min_total = int(state.get("min_raise_to", 0))
    max_total = stack + my_in
    amount = max(int(amount), min_total)
    if max_total <= 0:
        return {"action": "check"} if state.get("can_check") else {"action": "fold"}
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": amount}


def _safe_fallback(state: dict) -> dict:
    if isinstance(state, dict) and state.get("can_check"):
        return {"action": "check"}
    return {"action": "fold"}

