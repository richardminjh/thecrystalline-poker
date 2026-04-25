"""Safety net: a function that always returns a valid action dict.

Called when:
- decide() catches an exception
- input state is malformed
- any policy function fails

Strategy: never put more chips in than necessary.
- If we can check, check.
- If owed is small relative to pot, call.
- Otherwise fold.

This is the absolute last resort. Real decision logic lives in preflop.py
and postflop.py.
"""
from __future__ import annotations


def safe_action(state: dict | None) -> dict:
    """Return a valid action dict for any state, even None or garbage."""
    if not isinstance(state, dict):
        return {"action": "fold"}
    try:
        if state.get("can_check") is True:
            return {"action": "check"}
        owed = state.get("amount_owed", 0) or 0
        pot = state.get("pot", 0) or 0
        # Free option (somehow can_check wasn't set but owed is 0)
        if owed <= 0:
            return {"action": "check"}
        # Cheap call: owed less than 20% of pot
        if pot > 0 and owed / pot <= 0.20:
            return {"action": "call"}
        return {"action": "fold"}
    except Exception:
        return {"action": "fold"}