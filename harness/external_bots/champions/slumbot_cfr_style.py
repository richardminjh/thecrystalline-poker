"""Slumbot CFR-style Fullhouse adapter.

Original Slumbot code is not vendored. This adapter uses a compact public-CFR
shape: hand buckets, street-specific action abstractions, and stochastic mixed
actions with tighter all-in discipline for multiway Fullhouse tables.
"""
from __future__ import annotations

import random

import eval7

BOT_NAME = "Slumbot-CFR-Style"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]
_PREFLOP_BUCKETS = {
    4: {"AA", "KK", "QQ", "AKs"},
    3: {"JJ", "TT", "99", "AKo", "AQs", "AJs", "KQs"},
    2: {"88", "77", "66", "AQo", "ATs", "KJs", "QJs", "JTs", "T9s", "98s"},
    1: {"55", "44", "A9s", "A8s", "KTs", "QTs", "J9s", "T8s", "87s", "AJo", "KQo"},
}

_RAISE_FRACTIONS = {
    "flop": (0.38, 0.72, 1.15),
    "turn": (0.45, 0.82, 1.35),
    "river": (0.50, 0.95, 1.55),
}


def decide(game_state: dict) -> dict:
    try:
        state = game_state
        street = state["street"]
        hole = state["your_cards"]
        board = state.get("community_cards", [])
        owed = int(state.get("amount_owed", 0))
        pot = max(1, int(state.get("pot", 0)))
        stack = max(0, int(state.get("your_stack", 0)))
        my_in = int(state.get("your_bet_this_street", 0))
        facing = _facing(state)

        if street == "preflop":
            bucket = _preflop_bucket(hole)
        else:
            bucket = _postflop_bucket(hole, board)

        action = _mixed_action(bucket, street, facing)
        if action == "fold":
            return {"action": "fold"} if owed else {"action": "check"}
        if action == "passive":
            if state.get("can_check"):
                return {"action": "check"}
            if bucket <= 1 and owed > pot * 0.42:
                return {"action": "fold"}
            if bucket <= 2 and owed > stack * 0.22:
                return {"action": "fold"}
            return {"action": "call"}

        total = _abstract_raise_total(action, state, pot, my_in)
        if bucket <= 1 and total > my_in + stack * 0.40:
            return {"action": "call"} if owed and owed <= stack * 0.15 else {"action": "check"} if state.get("can_check") else {"action": "fold"}
        return _raise_total(state, total)
    except BaseException:
        return _safe_fallback(game_state)


def _mixed_action(bucket: int, street: str, facing: str) -> str:
    if street == "preflop":
        table = {
            4: {"none": (0.00, 0.02, 0.20, 0.78), "bet": (0.00, 0.14, 0.28, 0.58), "raise": (0.02, 0.18, 0.25, 0.55)},
            3: {"none": (0.00, 0.12, 0.46, 0.42), "bet": (0.08, 0.42, 0.36, 0.14), "raise": (0.28, 0.52, 0.15, 0.05)},
            2: {"none": (0.04, 0.32, 0.45, 0.19), "bet": (0.35, 0.48, 0.14, 0.03), "raise": (0.68, 0.28, 0.04, 0.00)},
            1: {"none": (0.18, 0.55, 0.22, 0.05), "bet": (0.72, 0.25, 0.03, 0.00), "raise": (0.90, 0.10, 0.00, 0.00)},
            0: {"none": (0.55, 0.42, 0.03, 0.00), "bet": (0.92, 0.08, 0.00, 0.00), "raise": (0.98, 0.02, 0.00, 0.00)},
        }
    else:
        table = {
            4: {"none": (0.00, 0.06, 0.30, 0.64), "bet": (0.00, 0.18, 0.36, 0.46), "raise": (0.04, 0.22, 0.34, 0.40)},
            3: {"none": (0.00, 0.20, 0.50, 0.30), "bet": (0.06, 0.42, 0.38, 0.14), "raise": (0.18, 0.52, 0.24, 0.06)},
            2: {"none": (0.00, 0.58, 0.34, 0.08), "bet": (0.32, 0.58, 0.09, 0.01), "raise": (0.56, 0.40, 0.04, 0.00)},
            1: {"none": (0.00, 0.72, 0.24, 0.04), "bet": (0.62, 0.36, 0.02, 0.00), "raise": (0.82, 0.18, 0.00, 0.00)},
            0: {"none": (0.00, 0.91, 0.09, 0.00), "bet": (0.86, 0.14, 0.00, 0.00), "raise": (0.96, 0.04, 0.00, 0.00)},
        }
    weights = table[bucket][facing]
    roll = random.random()
    labels = ("fold", "passive", "raise_small", "raise_large")
    acc = 0.0
    for label, weight in zip(labels, weights):
        acc += weight
        if roll <= acc:
            return label
    return "passive"


def _preflop_bucket(hole: list[str]) -> int:
    key = _hand_key(hole)
    for bucket, hands in _PREFLOP_BUCKETS.items():
        if key in hands:
            return bucket
    return 0


def _postflop_bucket(hole: list[str], board: list[str]) -> int:
    eq = _equity(hole, board, iters=44 if len(board) <= 3 else 34)
    if eq >= 0.78:
        return 4
    if eq >= 0.62:
        return 3
    if eq >= 0.49:
        return 2
    if eq >= 0.35 or _has_draw(hole + board):
        return 1
    return 0


def _equity(hole: list[str], board: list[str], iters: int) -> float:
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed)
        final_board = board + sample[2:]
        mine = eval7.evaluate([eval7.Card(c) for c in hole + final_board])
        theirs = eval7.evaluate([eval7.Card(c) for c in sample[:2] + final_board])
        wins += 1.0 if mine < theirs else 0.5 if mine == theirs else 0.0
    return wins / iters


def _abstract_raise_total(label: str, state: dict, pot: int, my_in: int) -> int:
    street = state.get("street", "flop")
    if street == "preflop":
        current = max(100, int(state.get("current_bet", 100)))
        mult = 2.4 if label == "raise_small" else 3.8
        return max(int(current * mult), int(state.get("min_raise_to", 0)))
    low, _mid, high = _RAISE_FRACTIONS.get(street, (0.5, 0.8, 1.2))
    frac = low if label == "raise_small" else high
    return my_in + int(pot * frac)


def _facing(state: dict) -> str:
    if int(state.get("amount_owed", 0)) <= 0:
        return "none"
    pressure = sum(
        1 for action in state.get("action_log", [])
        if action.get("street") == state.get("street") and action.get("action") in ("raise", "bet", "all_in")
    )
    return "raise" if pressure >= 2 else "bet"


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


def _has_draw(cards: list[str]) -> bool:
    suits = [c[1] for c in cards]
    if any(suits.count(s) >= 4 for s in "shdc"):
        return True
    rank_set = {_RANKS.index(c[0]) for c in cards}
    return any(len(rank_set & set(range(start, start + 5))) >= 4 for start in range(9))


def _raise_total(state: dict, amount: int) -> dict:
    stack = max(0, int(state.get("your_stack", 0)))
    my_in = int(state.get("your_bet_this_street", 0))
    min_total = int(state.get("min_raise_to", 0))
    max_total = stack + my_in
    amount = max(int(amount), min_total)
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": amount}


def _safe_fallback(state: dict) -> dict:
    if isinstance(state, dict) and state.get("can_check"):
        return {"action": "check"}
    return {"action": "fold"}

