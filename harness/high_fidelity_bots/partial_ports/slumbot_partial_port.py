"""Slumbot partial-port benchmark opponent.

This ports the reproducible parts of Slumbot-style public CFR play into the
Fullhouse interface: discrete action abstraction, bucketed equity, and mixed
strategies. It does not run Slumbot's original C++ strategy files.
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

BOT_NAME = "Slumbot-Partial-Port"
BOT_FIDELITY = "partial-port"

_PREFLOP = {
    4: {"AA", "KK", "QQ", "AKs"},
    3: {"JJ", "TT", "99", "AKo", "AQs", "AJs", "KQs"},
    2: {"88", "77", "66", "AQo", "ATs", "KJs", "QJs", "JTs", "T9s", "98s"},
    1: {"55", "44", "A9s", "A8s", "KTs", "QTs", "J9s", "T8s", "87s", "AJo", "KQo"},
}


def decide(game_state: dict) -> dict:
    try:
        v = view(game_state)
        bucket = _bucket(v)
        label = _sample(_dist(bucket, v))
        if label == "fold":
            return fold_or_check(v)
        if label == "passive":
            if v.owed and bucket <= 1 and v.owed > min(v.pot * 0.45, v.stack * 0.18):
                return {"action": "fold"}
            return passive(v)
        total = _sizing(label, v)
        if bucket <= 1 and total > v.my_in + v.stack * 0.38:
            return passive(v) if v.owed <= v.stack * 0.12 else fold_or_check(v)
        return legal_raise(v, total)
    except BaseException:
        return {"action": "check"} if isinstance(game_state, dict) and game_state.get("can_check") else {"action": "fold"}


def _bucket(v) -> int:
    if v.street == "preflop":
        key = hand_key(v.hole)
        for bucket, hands in _PREFLOP.items():
            if key in hands:
                return bucket
        return 0
    eq = equity_vs_random(v.hole, v.board, 62 if v.street == "flop" else 44)
    if eq >= 0.76:
        return 4
    if eq >= 0.61:
        return 3
    if eq >= 0.49:
        return 2
    if eq >= 0.35 or has_draw(v.hole + v.board):
        return 1
    return 0


def _dist(bucket: int, v) -> tuple[float, float, float, float]:
    facing = "none" if v.owed <= 0 else "raise" if v.pressure >= 2 else "bet"
    if v.street == "preflop":
        if preflop_raise_count(v) >= 2:
            facing = "raise"
        table = {
            4: {"none": (0.00, 0.02, 0.18, 0.80), "bet": (0.00, 0.13, 0.25, 0.62), "raise": (0.02, 0.16, 0.24, 0.58)},
            3: {"none": (0.00, 0.10, 0.48, 0.42), "bet": (0.08, 0.40, 0.37, 0.15), "raise": (0.28, 0.50, 0.17, 0.05)},
            2: {"none": (0.04, 0.30, 0.48, 0.18), "bet": (0.35, 0.48, 0.14, 0.03), "raise": (0.70, 0.26, 0.04, 0.00)},
            1: {"none": (0.18, 0.56, 0.21, 0.05), "bet": (0.74, 0.23, 0.03, 0.00), "raise": (0.90, 0.10, 0.00, 0.00)},
            0: {"none": (0.56, 0.41, 0.03, 0.00), "bet": (0.93, 0.07, 0.00, 0.00), "raise": (0.98, 0.02, 0.00, 0.00)},
        }
    else:
        table = {
            4: {"none": (0.00, 0.05, 0.32, 0.63), "bet": (0.00, 0.16, 0.38, 0.46), "raise": (0.04, 0.22, 0.34, 0.40)},
            3: {"none": (0.00, 0.20, 0.52, 0.28), "bet": (0.06, 0.42, 0.39, 0.13), "raise": (0.18, 0.52, 0.24, 0.06)},
            2: {"none": (0.00, 0.58, 0.34, 0.08), "bet": (0.32, 0.58, 0.09, 0.01), "raise": (0.58, 0.38, 0.04, 0.00)},
            1: {"none": (0.00, 0.72, 0.24, 0.04), "bet": (0.64, 0.34, 0.02, 0.00), "raise": (0.84, 0.16, 0.00, 0.00)},
            0: {"none": (0.00, 0.92, 0.08, 0.00), "bet": (0.88, 0.12, 0.00, 0.00), "raise": (0.97, 0.03, 0.00, 0.00)},
        }
    return table[bucket][facing]


def _sample(weights: tuple[float, float, float, float]) -> str:
    labels = ("fold", "passive", "small", "large")
    roll = random.random()
    acc = 0.0
    for label, weight in zip(labels, weights):
        acc += weight
        if roll <= acc:
            return label
    return "passive"


def _sizing(label: str, v) -> int:
    if v.street == "preflop":
        mult = 2.35 if label == "small" else 3.75
        return max(v.min_raise_to, int(max(v.current_bet, 100) * mult))
    small, large = {
        "flop": (0.42, 1.05),
        "turn": (0.50, 1.22),
        "river": (0.55, 1.45),
    }.get(v.street, (0.50, 1.10))
    frac = small if label == "small" else large
    return v.my_in + int(v.pot * frac)

