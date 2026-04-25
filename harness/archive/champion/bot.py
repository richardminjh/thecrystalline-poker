"""Materialised mutated bot entrypoint."""
import importlib, os, sys
_HERE = os.path.dirname(os.path.abspath(__file__))
_PKG = os.path.basename(_HERE)
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)
_decide_mod = importlib.import_module(f"{_PKG}.decide")
decide = _decide_mod.decide
BOT_NAME = getattr(_decide_mod, "BOT_NAME", _PKG)
