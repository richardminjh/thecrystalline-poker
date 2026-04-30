"""G5 partial-port benchmark opponent.

This is not a source-faithful ACPC bot. It ports the practical decision shape
we can reproduce under Fullhouse: multiple opponent ranges, robust equity, and
conservative risk control. See `harness/high_fidelity_bots/manifest.json`.
"""
from __future__ import annotations

from pathlib import Path
import random
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from harness.high_fidelity_bots.adapter import (  # noqa: E402
    equity_vs_pool,
    fold_or_check,
    hand_key,
    has_draw,
    legal_raise,
    passive,
    preflop_raise_count,
    range_pool,
    view,
)

BOT_NAME = "G5-Partial-Port"
BOT_FIDELITY = "partial-port"

_OPEN = {
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66",
    "AKs", "AQs", "AJs", "ATs", "A9s", "KQs", "KJs", "KTs", "QJs", "JTs", "T9s", "98s",
    "AKo", "AQo", "AJo", "KQo",
}
_CONTINUE = _OPEN | {"55", "44", "A8s", "A7s", "QTs", "J9s", "T8s", "87s", "KJo"}
_VALUE = {"AA", "KK", "QQ", "JJ", "AKs", "AKo"}


def decide(game_state: dict) -> dict:
    try:
        v = view(game_state)
        if v.street == "preflop":
            return _preflop(v)
        return _postflop(v)
    except BaseException:
        return {"action": "check"} if isinstance(game_state, dict) and game_state.get("can_check") else {"action": "fold"}


def _preflop(v):
    key = hand_key(v.hole)
    raises = preflop_raise_count(v)
    if raises >= 2:
        if key in {"AA", "KK", "QQ", "AKs"}:
            return legal_raise(v, max(v.min_raise_to, int(max(v.current_bet, 100) * 2.15)))
        if key in {"JJ", "TT", "AKo", "AQs"} and v.owed <= v.stack * 0.09:
            return {"action": "call"}
        return fold_or_check(v)
    if raises == 1:
        if key in _VALUE:
            return legal_raise(v, max(v.min_raise_to, int(max(v.current_bet, 100) * 3.0)))
        if key in _CONTINUE and v.owed <= v.stack * 0.075:
            return {"action": "call"}
        return fold_or_check(v)
    if key in _OPEN:
        open_size = 230 if v.active_players >= 5 else 280
        return legal_raise(v, v.my_in + open_size)
    return fold_or_check(v)


def _postflop(v):
    used = set(v.hole) | set(v.board)
    tight = range_pool(used, "AKQJT9", limit=90, suited_bias=0.55)
    standard = range_pool(used, "AKQJT987", limit=120, suited_bias=0.35)
    loose = range_pool(used, "AKQJT987654", limit=150, suited_bias=0.15)
    iters = 58 if v.street == "flop" else 42
    e_tight = equity_vs_pool(v.hole, v.board, tight, iters)
    e_std = equity_vs_pool(v.hole, v.board, standard, iters)
    e_loose = equity_vs_pool(v.hole, v.board, loose, iters)
    robust = min(e_tight, e_std) * 0.55 + e_loose * 0.20 + max(e_tight, e_std) * 0.25
    if v.pressure >= 2:
        robust -= 0.08
    pot_odds = v.owed / (v.pot + v.owed) if v.owed else 0.0
    draw_bonus = 0.045 if has_draw(v.hole + v.board) else 0.0

    if v.can_check:
        if robust >= 0.70:
            return legal_raise(v, v.my_in + int(v.pot * 0.78))
        if robust >= 0.57 and random.random() < 0.55:
            return legal_raise(v, v.my_in + int(v.pot * 0.52))
        return {"action": "check"}
    if v.owed > v.stack * 0.30 and robust < 0.63:
        return {"action": "fold"}
    if robust >= max(0.62, pot_odds + 0.20):
        return legal_raise(v, v.my_in + v.owed + int((v.pot + v.owed) * 0.72))
    if robust + draw_bonus >= pot_odds + 0.025:
        return passive(v)
    return {"action": "fold"}

