"""Fullhouse adapter for a locally staged, source-faithful G5 build.

This bot is intentionally not submission-compatible. It loads G5's original
MIT-licensed C# decision layer (`G5Gym`) and native C++ decision library from a
local runtime directory built by `build_g5_runtime.py`.
"""
from __future__ import annotations

from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[4]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.high_fidelity_bots.source_faithful.g5.bridge import G5Bridge

BOT_NAME = "G5-Source-Faithful"
BOT_FIDELITY = "source-faithful"

_BRIDGE = G5Bridge()


def decide(game_state: dict) -> dict:
    try:
        return _BRIDGE.decide(game_state)
    except BaseException:
        if isinstance(game_state, dict) and game_state.get("can_check"):
            return {"action": "check"}
        return {"action": "fold"}
