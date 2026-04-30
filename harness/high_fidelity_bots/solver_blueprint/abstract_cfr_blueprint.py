"""Compact abstract-CFR blueprint benchmark opponent.

This is a solver-blueprint tier opponent: runtime uses embedded abstraction
tables, not live solving. It is intentionally documented as abstracted and is
not a claim of full no-limit Hold'em GTO.
"""
from __future__ import annotations

from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.high_fidelity_bots.adapter import (  # noqa: E402
    equity_vs_random,
    fold_or_check,
    hand_key,
    has_draw,
    legal_raise,
    passive,
    preflop_raise_count,
    view,
)

BOT_NAME = "Abstract-CFR-Blueprint"
BOT_FIDELITY = "solver-blueprint"

_PRE_BUCKET = {
    5: {"AA", "KK", "QQ"},
    4: {"JJ", "TT", "AKs", "AKo", "AQs"},
    3: {"99", "88", "77", "AQo", "AJs", "ATs", "KQs", "KJs", "QJs", "JTs"},
    2: {"66", "55", "44", "A9s", "A8s", "KTs", "QTs", "T9s", "98s", "AJo", "KQo"},
    1: {"33", "22", "A7s", "A6s", "A5s", "A4s", "K9s", "Q9s", "J9s", "87s", "76s", "KJo"},
}

# Bucket x facing -> fold/passive/small/large. Exported as embedded constants so
# runtime does not read strategy files.
_BLUEPRINT = {
    5: {"none": (0.00, 0.00, 0.18, 0.82), "bet": (0.00, 0.10, 0.28, 0.62), "raise": (0.02, 0.14, 0.28, 0.56)},
    4: {"none": (0.00, 0.10, 0.46, 0.44), "bet": (0.04, 0.34, 0.42, 0.20), "raise": (0.16, 0.46, 0.28, 0.10)},
    3: {"none": (0.00, 0.38, 0.46, 0.16), "bet": (0.22, 0.56, 0.18, 0.04), "raise": (0.46, 0.44, 0.09, 0.01)},
    2: {"none": (0.02, 0.62, 0.30, 0.06), "bet": (0.46, 0.48, 0.06, 0.00), "raise": (0.72, 0.27, 0.01, 0.00)},
    1: {"none": (0.10, 0.74, 0.15, 0.01), "bet": (0.70, 0.29, 0.01, 0.00), "raise": (0.90, 0.10, 0.00, 0.00)},
    0: {"none": (0.34, 0.64, 0.02, 0.00), "bet": (0.88, 0.12, 0.00, 0.00), "raise": (0.98, 0.02, 0.00, 0.00)},
}


def decide(game_state: dict) -> dict:
    try:
        v = view(game_state)
        bucket = _bucket(v)
        facing = "none" if v.owed <= 0 else "raise" if v.pressure >= 2 or preflop_raise_count(v) >= 2 else "bet"
        action = _sample(_BLUEPRINT[bucket][facing])
        if action == "fold":
            return fold_or_check(v)
        if action == "passive":
            if v.owed and bucket <= 1 and v.owed > v.pot * 0.50:
                return {"action": "fold"}
            return passive(v)
        total = _size(action, bucket, v)
        if bucket <= 1 and total > v.my_in + v.stack * 0.35:
            return passive(v) if v.owed < v.stack * 0.10 else fold_or_check(v)
        return legal_raise(v, total)
    except BaseException:
        return {"action": "check"} if isinstance(game_state, dict) and game_state.get("can_check") else {"action": "fold"}


def _bucket(v) -> int:
    if v.street == "preflop":
        key = hand_key(v.hole)
        for bucket, hands in _PRE_BUCKET.items():
            if key in hands:
                return bucket
        return 0
    eq = equity_vs_random(v.hole, v.board, 72 if v.street == "flop" else 48)
    draw = has_draw(v.hole + v.board)
    if eq >= 0.82:
        return 5
    if eq >= 0.68:
        return 4
    if eq >= 0.55:
        return 3
    if eq >= 0.45:
        return 2
    if eq >= 0.34 or draw:
        return 1
    return 0


def _sample(weights: tuple[float, float, float, float]) -> str:
    labels = ("fold", "passive", "small", "large")
    roll = random.random()
    acc = 0.0
    for label, weight in zip(labels, weights):
        acc += weight
        if roll <= acc:
            return label
    return "passive"


def _size(label: str, bucket: int, v) -> int:
    if v.street == "preflop":
        base = max(v.current_bet, 100)
        mult = 2.4 if label == "small" else 3.6
        if bucket >= 5:
            mult += 0.5
        return max(v.min_raise_to, int(base * mult))
    small, large = {
        "flop": (0.36, 0.88),
        "turn": (0.44, 1.05),
        "river": (0.50, 1.25),
    }.get(v.street, (0.44, 1.0))
    frac = small if label == "small" else large
    return v.my_in + int(v.pot * frac)

