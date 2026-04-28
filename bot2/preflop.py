"""Preflop decision policy.

Inputs: HandContext, optional OpponentProfile (None for now).
Output: Decision (action + size).

Decision tree:
  1. Short stack (eff_bb < 15) -> push-fold using shoving_range
  2. Unopened pot -> open_range or fold
  3. Facing single open -> 3-bet, call, or fold (using three_bet_range,
     call_open_range)
  4. Facing 3-bet -> 4-bet, call, or fold (using four_bet_range,
     call_3bet_range)
  5. Facing 4-bet+ -> shove, call, or fold (using call_4bet_range)

Frequency mixing: hands at weight w in [0,1] are taken with probability w.
"""
from __future__ import annotations

import random

from .context import HandContext
from .decision import Decision
from .ranges import (
    Range,
    hand_key,
    open_range,
    call_open_range,
    three_bet_range,
    call_3bet_range,
    four_bet_range,
    call_4bet_range,
    shoving_range,
    stack_depth_class,
)


# Tunables
DEFAULT_OPEN_SIZE_BB = 2.5
DEFAULT_3BET_MULT = 3.0      # 3-bet to N x current_bet
DEFAULT_4BET_MULT = 2.3      # 4-bet to N x current_bet (smaller multiple, higher SPR)
SHORT_STACK_THRESHOLD_BB = 15.0
_NUTTED_PREFLOP = {"AA", "KK"}
_STRONG_PREFLOP = {"AA", "KK", "QQ", "AKs"}
_STACKOFF_3BET_RATIO = 0.18
_STACKOFF_4BET_RATIO = 0.18


def _take(range_: Range, key: str, rng: random.Random | None = None) -> bool:
    """Should we take this hand from this range? Handles frequency mixing.

    Weight 1.0 -> always take.
    Weight 0.0 / missing -> never take.
    Weight 0.5 -> take 50% of the time.
    """
    weight = range_.get(key, 0.0)
    if weight <= 0:
        return False
    if weight >= 1.0:
        return True
    r = rng if rng is not None else random
    return r.random() < weight


def _opener_position(ctx: HandContext) -> str | None:
    """Identify the position of the original opener (first preflop raiser)."""
    if not ctx.tagged_log:
        return None
    for entry in ctx.tagged_log:
        if entry["street"] != "preflop":
            break
        if entry["action"] in ("raise", "all_in"):
            seat = entry["seat"]
            from .context import _seat_to_position
            return _seat_to_position(seat, ctx.dealer_seat, ctx.n_players)
    return None


def _three_bettor_position(ctx: HandContext) -> str | None:
    """Identify position of the 3-bettor (second preflop raiser)."""
    if not ctx.tagged_log:
        return None
    raisers = [e for e in ctx.tagged_log
               if e["street"] == "preflop" and e["action"] in ("raise", "all_in")]
    if len(raisers) < 2:
        return None
    seat = raisers[1]["seat"]
    from .context import _seat_to_position
    return _seat_to_position(seat, ctx.dealer_seat, ctx.n_players)


def _pressure_ratio(ctx: HandContext) -> float:
    """Call cost as fraction of stack available at the start of this action."""
    return ctx.owed / max(ctx.my_stack + ctx.my_bet_this_street, 1)


def _current_bet_ratio(ctx: HandContext) -> float:
    """Current total bet as a fraction of our action-start stack."""
    current_bet = ctx.raw.get("current_bet", 0) or 0
    return current_bet / max(ctx.my_stack + ctx.my_bet_this_street, 1)


def preflop_action(ctx: HandContext, opp_profile=None, rng: random.Random | None = None) -> Decision:
    """Return a Decision for the preflop spot described by ctx.

    opp_profile is currently ignored (slice 3 will wire opponent modeling in).
    rng is for deterministic testing — pass random.Random(seed) for reproducibility.
    """
    rand = rng if rng is not None else random
    key = hand_key(ctx.hole)
    pos = ctx.position
    eff_bb = ctx.eff_stack_bb
    depth = stack_depth_class(eff_bb)

    # ---- Short stack: push-fold mode ----
    if eff_bb <= SHORT_STACK_THRESHOLD_BB:
        push_range = shoving_range(eff_bb, pos)
        if _take(push_range, key, rand):
            return Decision(kind="shove", size_bb=eff_bb, intent="commit")
        if ctx.can_check:
            return Decision(kind="check")
        return Decision(kind="fold")

    # ---- Facing 4-bet (or more) ----
    if ctx.facing_4bet or ctx.n_preflop_raises >= 3:
        if (_pressure_ratio(ctx) >= _STACKOFF_4BET_RATIO
                or _current_bet_ratio(ctx) >= 0.25):
            if key in _NUTTED_PREFLOP:
                return Decision(kind="five_bet_shove", size_bb=eff_bb, intent="commit")
            return Decision(kind="fold")

        opener_pos = _three_bettor_position(ctx) or "BTN"
        call_range = call_4bet_range(pos, opener_pos, eff_bb)
        if _take(call_range, key, rand):
            return Decision(kind="call", intent="commit")
        # Premium re-raise = 5-bet shove
        five_bet_value = {"AA", "KK"}
        if key in five_bet_value:
            return Decision(kind="five_bet_shove", size_bb=eff_bb, intent="commit")
        return Decision(kind="fold")

    # ---- Facing 3-bet ----
    if ctx.facing_3bet:
        three_bettor_pos = _three_bettor_position(ctx) or "BB"
        if (_pressure_ratio(ctx) >= _STACKOFF_3BET_RATIO
                or _current_bet_ratio(ctx) >= 0.25):
            if key in _NUTTED_PREFLOP:
                return Decision(kind="four_bet", intent="value")
            if key in _STRONG_PREFLOP and _pressure_ratio(ctx) <= 0.22:
                return Decision(kind="call", intent="pot_control")
            return Decision(kind="fold")

        # Tighten our response if 3-bettor is reliably nutted (low 3-bet freq)
        is_tight_3better = (
            opp_profile is not None
            and opp_profile.three_bet_reliable
            and opp_profile.three_bet < 0.045
        )
        # Loosen our response (more calls / 4-bets) if 3-bettor is loose
        is_loose_3better = (
            opp_profile is not None
            and opp_profile.three_bet_reliable
            and opp_profile.three_bet > 0.10
        )

        # Try 4-betting first
        fourbet_r = four_bet_range(pos, three_bettor_pos, eff_bb)
        if is_loose_3better:
            # Add JJ as a 4-bet bluff/value vs loose 3-bettor
            fourbet_r = dict(fourbet_r)
            fourbet_r.setdefault("JJ", 0.5)
            fourbet_r.setdefault("AQs", 0.5)
        if _take(fourbet_r, key, rand):
            return Decision(kind="four_bet", intent="value")

        # Then calling
        call_r = call_3bet_range(pos, three_bettor_pos, eff_bb)
        if is_tight_3better:
            # Strip everything except premium calls vs nuts-only 3-bettor
            call_r = {k: v for k, v in call_r.items() if k in ("AQs", "KQs")}
        if _take(call_r, key, rand):
            return Decision(kind="call", intent="value")
        return Decision(kind="fold")

    # ---- Facing single open ----
    if ctx.n_preflop_raises >= 1:
        opener_pos = _opener_position(ctx) or "BTN"
        # Try 3-betting first
        threebet_r = three_bet_range(pos, opener_pos, eff_bb)
        if _take(threebet_r, key, rand):
            return Decision(kind="three_bet", intent="value")
        # Then calling
        call_r = call_open_range(pos, opener_pos, eff_bb)
        if _take(call_r, key, rand):
            return Decision(kind="call", intent="value")
        # If we can check (BB with no raise from limpers, etc.), check
        if ctx.can_check:
            return Decision(kind="check")
        return Decision(kind="fold")

    # ---- Unopened pot ----
    open_r = open_range(pos, eff_bb)
    if _take(open_r, key, rand):
        return Decision(kind="open_raise", size_bb=DEFAULT_OPEN_SIZE_BB, intent="value")
    if ctx.can_check:
        return Decision(kind="check")
    return Decision(kind="fold")
