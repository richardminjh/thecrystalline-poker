"""Slumbot-lite — Jackson 2017 style action abstraction.

Slumbot's signature: discrete bet sizes per street (3 sizes typically), CFR-trained
strategy stored as a bucket -> action distribution lookup. We approximate the
trained strategy with hand-tuned values informed by published GTO solver outputs.
"""
from __future__ import annotations
import random
import eval7

BOT_NAME = "Slumbot-Lite"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]

# Action abstraction: 3 raise sizes per street
RAISE_SIZES = {
    "preflop": [2.5, 3.5, 5.0],   # multiples of BB
    "flop":    [0.5, 0.75, 1.5],   # fractions of pot
    "turn":    [0.66, 1.0, 1.5],
    "river":   [0.55, 1.0, 2.0],
}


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


def _bucket(eq):
    """Map equity to one of 5 buckets."""
    if eq >= 0.75:
        return 4  # crushing
    if eq >= 0.60:
        return 3  # strong
    if eq >= 0.48:
        return 2  # marginal
    if eq >= 0.35:
        return 1  # weak draw
    return 0      # trash


# Bucket -> action distribution (mimics CFR-converged strategy on standard abstractions)
# Format: {bucket: {street: {(facing_action): action_dist}}}
# action_dist sums to 1 for stochastic mixing
STRATEGY = {
    # Trash bucket
    0: {
        "preflop": {"none": {"fold": 0.7, "check_call": 0.3}, "open": {"fold": 0.95, "check_call": 0.05}, "raise": {"fold": 1.0}},
        "flop":    {"none": {"check_call": 0.85, "raise_min": 0.15}, "bet": {"fold": 0.85, "check_call": 0.15}},
        "turn":    {"none": {"check_call": 0.95, "raise_min": 0.05}, "bet": {"fold": 0.95, "check_call": 0.05}},
        "river":   {"none": {"check_call": 1.0}, "bet": {"fold": 1.0}},
    },
    # Weak/draw
    1: {
        "preflop": {"none": {"fold": 0.45, "check_call": 0.40, "raise_min": 0.15}, "open": {"fold": 0.75, "check_call": 0.20, "raise_min": 0.05}, "raise": {"fold": 0.9, "check_call": 0.1}},
        "flop":    {"none": {"check_call": 0.55, "raise_min": 0.30, "raise_mid": 0.15}, "bet": {"fold": 0.55, "check_call": 0.40, "raise_mid": 0.05}},
        "turn":    {"none": {"check_call": 0.7, "raise_min": 0.30}, "bet": {"fold": 0.65, "check_call": 0.35}},
        "river":   {"none": {"check_call": 0.85, "raise_mid": 0.15}, "bet": {"fold": 0.7, "check_call": 0.30}},
    },
    # Marginal
    2: {
        "preflop": {"none": {"check_call": 0.4, "raise_min": 0.45, "raise_mid": 0.15}, "open": {"check_call": 0.55, "raise_min": 0.30, "raise_mid": 0.15}, "raise": {"fold": 0.4, "check_call": 0.55, "raise_mid": 0.05}},
        "flop":    {"none": {"check_call": 0.30, "raise_min": 0.45, "raise_mid": 0.25}, "bet": {"check_call": 0.65, "raise_mid": 0.30, "raise_max": 0.05}},
        "turn":    {"none": {"check_call": 0.30, "raise_mid": 0.50, "raise_max": 0.20}, "bet": {"check_call": 0.55, "raise_mid": 0.40, "raise_max": 0.05}},
        "river":   {"none": {"check_call": 0.40, "raise_mid": 0.55, "raise_max": 0.05}, "bet": {"check_call": 0.55, "raise_mid": 0.40, "raise_max": 0.05}},
    },
    # Strong
    3: {
        "preflop": {"none": {"raise_min": 0.50, "raise_mid": 0.40, "raise_max": 0.10}, "open": {"raise_mid": 0.55, "raise_max": 0.30, "check_call": 0.15}, "raise": {"check_call": 0.40, "raise_max": 0.55, "fold": 0.05}},
        "flop":    {"none": {"raise_mid": 0.55, "raise_max": 0.35, "check_call": 0.10}, "bet": {"raise_mid": 0.45, "raise_max": 0.35, "check_call": 0.20}},
        "turn":    {"none": {"raise_mid": 0.55, "raise_max": 0.40, "check_call": 0.05}, "bet": {"raise_mid": 0.40, "raise_max": 0.50, "check_call": 0.10}},
        "river":   {"none": {"raise_mid": 0.55, "raise_max": 0.40, "check_call": 0.05}, "bet": {"raise_mid": 0.40, "raise_max": 0.55, "check_call": 0.05}},
    },
    # Crushing
    4: {
        "preflop": {"none": {"raise_max": 0.85, "raise_mid": 0.15}, "open": {"raise_max": 0.85, "raise_mid": 0.15}, "raise": {"raise_max": 0.95, "check_call": 0.05}},
        "flop":    {"none": {"raise_max": 0.55, "raise_mid": 0.40, "check_call": 0.05}, "bet": {"raise_max": 0.65, "raise_mid": 0.30, "check_call": 0.05}},
        "turn":    {"none": {"raise_max": 0.65, "raise_mid": 0.30, "check_call": 0.05}, "bet": {"raise_max": 0.85, "raise_mid": 0.10, "check_call": 0.05}},
        "river":   {"none": {"raise_max": 0.75, "raise_mid": 0.20, "check_call": 0.05}, "bet": {"raise_max": 0.85, "check_call": 0.10, "raise_mid": 0.05}},
    },
}


def _facing(state):
    log = state.get("action_log", [])
    n_raises = sum(1 for a in log
                    if a.get("street") == state["street"] and a.get("action") in ("raise", "bet", "all_in"))
    if state["amount_owed"] == 0:
        return "none"
    if n_raises >= 2:
        return "raise"
    if state["street"] == "preflop":
        return "open"
    return "bet"


def _sample_action(dist):
    r = random.random()
    cum = 0.0
    for action, p in dist.items():
        cum += p
        if r < cum:
            return action
    return list(dist.keys())[0]


def _size_chips(action_label, street, pot, min_raise_to):
    sizes = RAISE_SIZES[street]
    if street == "preflop":
        bb = 100
        if action_label == "raise_min":
            return max(min_raise_to, int(bb * sizes[0]))
        if action_label == "raise_mid":
            return max(min_raise_to, int(bb * sizes[1]))
        return max(min_raise_to, int(bb * sizes[2]))
    if action_label == "raise_min":
        return max(min_raise_to, int(pot * sizes[0]))
    if action_label == "raise_mid":
        return max(min_raise_to, int(pot * sizes[1]))
    return max(min_raise_to, int(pot * sizes[2]))


def decide(state):
    try:
        hole = state["your_cards"]
        community = state.get("community_cards", [])
        pot = state["pot"]
        owed = state["amount_owed"]
        stack = state["your_stack"]
        my_in = state.get("your_bet_this_street", 0)
        min_raise_to = state["min_raise_to"]
        street = state["street"]

        # Compute equity & bucket
        if street == "preflop":
            # Use lookup key for speed
            key = _hand_key(hole)
            STRONG = {"AA","KK","QQ","JJ","TT","AKs","AKo"}
            CRUSH = {"AA","KK"}
            TRASH_PREFIX = ("2","3","4","5")
            if key in CRUSH:
                bucket = 4
            elif key in STRONG:
                bucket = 3
            elif key[0] in "AKQJ" or key[0] == key[1]:
                bucket = 2
            elif key[0] in "T98" and key.endswith("s"):
                bucket = 1
            else:
                bucket = 0
        else:
            iters = {"flop": 70, "turn": 55, "river": 45}.get(street, 50)
            eq = _equity(hole, community, iters=iters)
            bucket = _bucket(eq)

        facing = _facing(state)
        dist = STRATEGY[bucket][street].get(facing, STRATEGY[bucket][street].get("none", {"check_call": 1.0}))
        chosen = _sample_action(dist)

        if chosen == "fold":
            return {"action": "fold"}
        if chosen == "check_call":
            if state["can_check"]:
                return {"action": "check"}
            # Risk control: large call vs trash -> fold
            if bucket == 0 and owed > pot * 0.5:
                return {"action": "fold"}
            return {"action": "call"}

        # Raise
        size = _size_chips(chosen, street, pot, min_raise_to)
        # Tighten: never raise > stack/2 with bucket <=1
        if bucket <= 1 and size > (stack + my_in) * 0.5:
            return {"action": "call" if owed > 0 else "check"}
        return _legal_raise(size + my_in, state)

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
