"""Submission entrypoint.

The engine sandbox loads this file via spec_from_file_location. We add
the parent dir to sys.path so the `bot2.*` package imports resolve.
"""
from __future__ import annotations

import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

from bot2.decide import decide, reset_match_state, BOT_NAME, BOT_AVATAR  # noqa: E402,F401

__all__ = ["decide", "reset_match_state", "BOT_NAME", "BOT_AVATAR"]
