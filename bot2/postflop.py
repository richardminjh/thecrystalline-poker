"""Postflop decision policy.

Inputs: HandContext, optional OpponentProfile.
Output: Decision.

Core flow:
  1. Estimate villain's range from action sequence (default ranges; opponent
     profile takes over in slice 3).
  2. Compute equity vs that range using bot2/equity.py.
  3. SPR + equity + facing-bet -> action.

Decision rules:
  - eq >= 0.85: very strong, bet large for value / raise vs bets
  - eq >= 0.65: strong, bet for value, call most bets
  - eq >= 0.50: marginal-strong, bet thin / call cheap
  - eq >= 0.35: marginal-weak, check/call only with right pot odds
  - eq <  0.35: weak, fold to most bets, occasional bluff
"""
from __future__ import annotations

import random

from .context import HandContext
from .decision import Decision
from .equity import equity_vs_range, equity_vs_random
from .ranges import (
    Range,
    assume_villain_open_range,
    assume_villain_3bet_range,
    assume_villain_4bet_range,
)


# --- Tunables ---------------------------------------------------------------
DEFAULT_EQUITY_ITERS_FLOP = 150
DEFAULT_EQUITY_ITERS_TURN = 120
DEFAULT_EQUITY_ITERS_RIVER = 80

# Bet sizing fractions of pot
SIZE_VALUE_LARGE = 0.75
SIZE_VALUE_STANDARD = 0.66
SIZE_VALUE_SMALL = 0.45     # thin value or pot control
SIZE_BLUFF_DRY = 0.50       # smaller bluffs on dry boards
SIZE_BLUFF_WET = 0.66       # bigger bluffs on wet boards (semi-bluff with equity)
SIZE_PROTECTION = 0.55

# Bluff frequencies (rough — tuned later)
BLUFF_FREQ_DRY_CBET = 0.40
BLUFF_FREQ_WET_CBET = 0.25
BLUFF_FREQ_RAISE = 0.05

# Realisation factor: equity threshold to call is pot_odds / realisation
# This accounts for the fact that we don't always realise our equity (we may
# face more bets, miss draws, etc.). Lower = more cautious calling.
REALISATION_DEFAULT = 0.85
REALISATION_OOP = 0.75      # out-of-position discount


def _board_texture(board: list[str]) -> dict:
    """Classify the board for sizing decisions."""
    if not board:
        return {"dry": True, "wet": False, "paired": False, "monotone": False, "high": False}
    ranks = [c[0] for c in board]
    suits = [c[1] for c in board]
    rv = "23456789TJQKA"
    rank_idx = sorted([rv.index(r) for r in ranks])

    paired = len(set(ranks)) < len(ranks)
    monotone = len(set(suits)) == 1
    two_tone = len(set(suits)) == 2
    connected = (max(rank_idx) - min(rank_idx)) <= 4 if len(rank_idx) >= 3 else False
    high = max(rank_idx) >= rv.index("T")

    wet = monotone or connected or (two_tone and high)
    return {
        "dry": not wet and not paired,
        "wet": wet,
        "paired": paired,
        "monotone": monotone,
        "two_tone": two_tone,
        "connected": connected,
        "high": high,
    }


def _estimate_villain_range(ctx: HandContext, opp_profile=None) -> Range:
    """Estimate villain's range, using profile when reliable.

    Slice 3: now uses bot2/opponent/range_inference.py to shift the range
    based on observed frequencies.
    """
    if not ctx.tagged_log:
        return assume_villain_open_range("BTN")  # safe default

    # Determine villain's position (used as fallback if profile unreliable)
    opp_seat = ctx.primary_opponent
    if opp_seat is not None:
        from .context import _seat_to_position
        villain_pos = _seat_to_position(opp_seat, ctx.dealer_seat, ctx.n_players)
    else:
        villain_pos = "BTN"  # uncertain default

    # Use the inference layer
    from .opponent.range_inference import infer_villain_range_from_action
    return infer_villain_range_from_action(
        opp_profile=opp_profile,
        n_preflop_raises=ctx.n_preflop_raises,
        villain_position=villain_pos,
    )


def _iters_for_street(street: str) -> int:
    return {
        "flop": DEFAULT_EQUITY_ITERS_FLOP,
        "turn": DEFAULT_EQUITY_ITERS_TURN,
        "river": DEFAULT_EQUITY_ITERS_RIVER,
    }.get(street, DEFAULT_EQUITY_ITERS_FLOP)


def _spr_class(spr: float) -> str:
    if spr < 1.5:
        return "low"
    if spr < 6:
        return "medium"
    return "high"


def postflop_action(
    ctx: HandContext,
    opp_profile=None,
    profile_table=None,
    rng: random.Random | None = None,
) -> Decision:
    """Return a Decision for the postflop spot described by ctx."""
    rand = rng if rng is not None else random

    # Compute equity vs estimated villain range
    villain_range = _estimate_villain_range(ctx, opp_profile)
    iters = _iters_for_street(ctx.street)
    eq = equity_vs_range(ctx.hole, ctx.board, villain_range, iters=iters)

    # Multiway discount: if 3+ active opponents, our true equity is lower
    # because we need to beat the strongest of multiple ranges.
    if len(ctx.active_opponents) >= 2:
        eq = eq * 0.85  # rough discount

    texture = _board_texture(ctx.board)
    spr_class = _spr_class(ctx.spr)

    # ---- Facing a bet ----
    if not ctx.can_check:
        return _facing_bet_decision(ctx, eq, texture, spr_class, rand)

    # ---- Checked to us ----
    return _checked_to_decision(ctx, eq, texture, spr_class, rand)


def _facing_bet_decision(ctx: HandContext, eq: float, texture: dict,
                         spr_class: str, rand: random.Random) -> Decision:
    """We have to act facing a bet. Compute pot odds vs equity."""
    pot = ctx.pot
    owed = ctx.owed

    # Pot odds: fraction of new pot we're putting in
    if owed <= 0:
        # Shouldn't happen if can_check is False, but be safe
        return Decision(kind="check")
    pot_odds = owed / (pot + owed)

    # Required equity (with realisation discount)
    realisation = REALISATION_OOP if ctx.position in ("SB", "BB", "UTG") else REALISATION_DEFAULT
    needed_eq = pot_odds / realisation

    # ---- Very strong: raise for value ----
    if eq >= 0.80:
        return Decision(kind="raise", size_frac=SIZE_VALUE_LARGE, intent="value")

    # ---- Strong: usually raise on the right SPR, otherwise call ----
    if eq >= 0.70:
        if spr_class == "low":
            # Low SPR: commit
            return Decision(kind="raise", size_frac=SIZE_VALUE_STANDARD, intent="commit")
        if spr_class == "medium":
            return Decision(kind="raise", size_frac=SIZE_VALUE_STANDARD, intent="value")
        # High SPR: more cautious — sometimes raise, sometimes call
        if rand.random() < 0.5:
            return Decision(kind="raise", size_frac=SIZE_VALUE_SMALL, intent="value")
        return Decision(kind="call", intent="value")

    # ---- Decent: call if equity meets threshold ----
    if eq >= needed_eq + 0.10:
        # We have enough equity plus a margin
        return Decision(kind="call", intent="value")

    if eq >= needed_eq:
        # Exactly meeting threshold — call when SPR or pot odds favorable
        return Decision(kind="call", intent="thin_value")

    # ---- Bluff-raise on wet boards with some equity ----
    if (eq >= 0.30 and texture.get("wet")
            and rand.random() < BLUFF_FREQ_RAISE):
        return Decision(kind="raise", size_frac=SIZE_BLUFF_WET, intent="bluff")

    # ---- Otherwise fold ----
    return Decision(kind="fold")


def _checked_to_decision(ctx: HandContext, eq: float, texture: dict,
                         spr_class: str, rand: random.Random) -> Decision:
    """Action is on us with the option to check. Decide bet vs check."""

    # ---- Very strong: bet large for value ----
    if eq >= 0.80:
        size = SIZE_VALUE_LARGE
        return Decision(kind="bet", size_frac=size, intent="value")

    # ---- Strong: standard value bet ----
    if eq >= 0.65:
        size = SIZE_VALUE_STANDARD
        return Decision(kind="bet", size_frac=size, intent="value")

    # ---- Marginal-strong: thin value or check ----
    if eq >= 0.55:
        # On dry boards, thin value bet
        if texture.get("dry"):
            return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
        # On wet boards, more cautious — check (we can't be sure ahead)
        if ctx.is_aggressor:
            # As aggressor, we should still cbet sometimes for protection
            if rand.random() < 0.5:
                return Decision(kind="bet", size_frac=SIZE_PROTECTION, intent="protection")
        return Decision(kind="check")

    # ---- C-bet bluff path: as preflop aggressor on dry boards ----
    if ctx.is_aggressor:
        bluff_freq = BLUFF_FREQ_DRY_CBET if texture.get("dry") else BLUFF_FREQ_WET_CBET
        # Less likely to bluff with absolute trash
        if eq < 0.20:
            bluff_freq *= 0.5
        if rand.random() < bluff_freq:
            size = SIZE_BLUFF_DRY if texture.get("dry") else SIZE_BLUFF_WET
            return Decision(kind="bet", size_frac=size, intent="bluff")

    # ---- Default: check ----
    return Decision(kind="check")