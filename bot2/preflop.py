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
_EARLY_GAME_NUTS = {"AA"}
_STRONG_PREFLOP = {"AA", "KK", "QQ", "AKs"}
_STACKOFF_3BET_RATIO = 0.18
_STACKOFF_4BET_RATIO = 0.18
_EARLY_HAND_STACKOFF_LIMIT = 20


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


def _hand_index(ctx: HandContext) -> int | None:
    """Parse engine hand ids like h00017; return None if unavailable."""
    hand_id = ctx.raw.get("hand_id")
    if not isinstance(hand_id, str):
        return None
    digits = "".join(ch for ch in hand_id if ch.isdigit())
    if not digits:
        return None
    try:
        return int(digits)
    except ValueError:
        return None


def _early_game_stackoff_allowed(ctx: HandContext, key: str) -> bool:
    """Before hand 20, commit stacks only with literal preflop nuts."""
    hand_idx = _hand_index(ctx)
    if hand_idx is None or hand_idx >= _EARLY_HAND_STACKOFF_LIMIT:
        return True
    return key in _EARLY_GAME_NUTS


def preflop_action(
    ctx: HandContext,
    opp_profile=None,
    profile_table=None,
    rng: random.Random | None = None,
) -> Decision:
    """Return a Decision for the preflop spot described by ctx.

    opp_profile/profile_table are optional opponent-model inputs.
    rng is for deterministic testing — pass random.Random(seed) for reproducibility.
    """
    rand = rng if rng is not None else random
    key = hand_key(ctx.hole)
    pos = ctx.position
    eff_bb = ctx.eff_stack_bb
    depth = stack_depth_class(eff_bb)

    # ---- Facing 4-bet (or more) ----
    if ctx.facing_4bet or ctx.n_preflop_raises >= 3:
        if (_pressure_ratio(ctx) >= _STACKOFF_4BET_RATIO
                or _current_bet_ratio(ctx) >= 0.25):
            if not _early_game_stackoff_allowed(ctx, key):
                return Decision(kind="fold")
            if key in _NUTTED_PREFLOP:
                return Decision(kind="five_bet_shove", size_bb=eff_bb, intent="commit")
            return Decision(kind="fold")

        opener_pos = _three_bettor_position(ctx) or "BTN"
        call_range = call_4bet_range(pos, opener_pos, eff_bb)
        if _take(call_range, key, rand):
            return Decision(kind="call", intent="commit")
        # Premium re-raise = 5-bet shove
        five_bet_value = {"AA", "KK"}
        if key in five_bet_value and _early_game_stackoff_allowed(ctx, key):
            return Decision(kind="five_bet_shove", size_bb=eff_bb, intent="commit")
        return Decision(kind="fold")

    # ---- Facing 3-bet ----
    if ctx.facing_3bet:
        three_bettor_pos = _three_bettor_position(ctx) or "BB"
        if (_pressure_ratio(ctx) >= _STACKOFF_3BET_RATIO
                or _current_bet_ratio(ctx) >= 0.25):
            if not _early_game_stackoff_allowed(ctx, key):
                return Decision(kind="fold")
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
            # Add strong blockers/value-bluffs only vs reliably loose 3-bettors.
            fourbet_r = dict(fourbet_r)
            fourbet_r.setdefault("AKs", 1.0)
            fourbet_r.setdefault("A5s", 0.3)
            fourbet_r.setdefault("JJ", 0.5)
            fourbet_r.setdefault("AQs", 0.5)
        if _take(fourbet_r, key, rand):
            return Decision(kind="four_bet", intent="value")

        # Then calling
        call_r = call_3bet_range(pos, three_bettor_pos, eff_bb)
        if is_tight_3better:
            # Strip everything except premium calls vs nuts-only 3-bettor
            call_r = {k: v for k, v in call_r.items() if k in ("AQs", "KQs")}
        else:
            call_r = dict(call_r)
            call_r.setdefault("QQ", 1.0)
            call_r.setdefault("AKs", 1.0)
            call_r.setdefault("AKo", 0.7)
        if _take(call_r, key, rand):
            return Decision(kind="call", intent="value")
        return Decision(kind="fold")

    # ---- Short stack: push-fold mode ----
    if eff_bb <= SHORT_STACK_THRESHOLD_BB:
        push_range = shoving_range(eff_bb, pos)
        if _take(push_range, key, rand):
            return Decision(kind="shove", size_bb=eff_bb, intent="commit")
        if ctx.can_check:
            return Decision(kind="check")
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
    open_r = _apply_steal_expansion(open_r, ctx, profile_table)
    if _take(open_r, key, rand):
        return Decision(kind="open_raise", size_bb=DEFAULT_OPEN_SIZE_BB, intent="value")
    if ctx.can_check:
        return Decision(kind="check")
    return Decision(kind="fold")


def _late_position_steal_bonus(ctx: HandContext, profile_table=None) -> float:
    """Return steal expansion strength for late-position unopened pots."""
    if ctx.position not in ("CO", "BTN", "SB"):
        return 0.0
    if ctx.eff_stack_bb < 20:
        return 0.0
    if profile_table is None:
        return 0.5
    opponents = [s for s in ctx.active_opponents if s is not None]
    if not opponents:
        return 0.0
    allowed = 0
    reliable_targets = 0
    for seat in opponents:
        profile = profile_table.get(seat)
        if _opponent_allows_steal(profile):
            allowed += 1
        if profile is not None and (profile.vpip_reliable or profile.aggression_reliable):
            reliable_targets += 1
    if allowed != len(opponents):
        return 0.0
    return 1.0 if reliable_targets else 0.6


def _opponent_allows_steal(profile) -> bool:
    """True when an opponent is unlikely to punish wider late opens."""
    if profile is None:
        return True
    if profile.three_bet_reliable and profile.three_bet > 0.10:
        return False
    if profile.aggression_reliable and profile.aggression_factor > 0.55:
        return False
    if profile.vpip_reliable and profile.vpip > 0.42 and profile.pfr > 0.26:
        return False
    if profile.vpip_reliable and profile.vpip < 0.30:
        return True
    if profile.aggression_reliable and profile.aggression_factor < 0.35:
        return True
    if profile.pfr_reliable and profile.pfr < 0.20:
        return True
    return not (
        profile.vpip_reliable
        or profile.pfr_reliable
        or profile.three_bet_reliable
        or profile.aggression_reliable
    )


def _apply_steal_expansion(open_r: Range, ctx: HandContext, profile_table=None) -> Range:
    """Add a conservative late-position steal overlay versus passive/tight seats."""
    bonus = _late_position_steal_bonus(ctx, profile_table)
    if bonus <= 0:
        return open_r

    expanded = dict(open_r)
    if ctx.position == "CO":
        additions = {
            "K6s": 1.0, "K5s": 1.0, "K4s": 0.8, "K3s": 0.8, "K2s": 0.8,
            "Q8s": 1.0, "Q7s": 0.8, "J8s": 0.8, "T7s": 0.6,
            "A9o": 0.8, "A8o": 0.6, "KTo": 0.8, "QTo": 0.6,
            "K9o": 0.7, "Q9o": 0.6, "JTo": 0.6,
        }
    elif ctx.position == "BTN":
        additions = {
            "A6o": 1.0, "A5o": 1.0, "A4o": 0.8, "A3o": 0.8, "A2o": 0.8,
            "K9o": 1.0, "Q9o": 0.8, "J9o": 0.8,
            "Q4s": 0.8, "Q3s": 0.7, "Q2s": 0.7,
            "J6s": 0.8, "J5s": 0.7, "T6s": 0.7, "96s": 0.6,
            "K8o": 0.8, "K7o": 0.7, "K6o": 0.6,
            "Q8o": 0.7, "J8o": 0.6, "T8o": 0.6, "98o": 0.6,
        }
    else:  # SB
        additions = {
            "K8o": 0.9, "K7o": 0.8, "K6o": 0.7, "K5o": 0.6,
            "Q8o": 0.8, "Q7o": 0.7, "J8o": 0.7, "J7o": 0.6,
            "T8o": 0.7, "T7o": 0.6, "98o": 0.7, "87o": 0.6,
            "42s": 0.6, "32s": 0.6,
        }

    for key, weight in additions.items():
        weighted = min(1.0, weight * bonus)
        expanded[key] = max(expanded.get(key, 0.0), weighted)
    return expanded
