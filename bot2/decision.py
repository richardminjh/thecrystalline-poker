"""Decision: the intermediate type policies return.

Not the same as the engine action dict. The decide() entrypoint converts
this to the engine format, applying legal-bet snapping and stack-aware
sizing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


DecisionKind = Literal[
    "fold",
    "check",
    "call",
    "open_raise",
    "three_bet",
    "four_bet",
    "five_bet_shove",
    "shove",
    "bet",
    "raise",
]


@dataclass
class Decision:
    """A policy's chosen action, before legal-bet snapping.

    kind: what kind of action
    size_bb: target size in BIG BLINDS (decide() converts to chips)
        - For raise/3bet/4bet: the total bet size in BB
        - For bet (postflop): bet size in BB
        - For check/call/fold: ignored
    size_frac: alternative — pot fraction for postflop bets
    intent: 'value' | 'bluff' | 'thin_value' | 'protection' | 'commit' | None
        used by exploit layer to decide whether to deviate
    """
    kind: DecisionKind
    size_bb: float | None = None
    size_frac: float | None = None
    intent: str | None = None