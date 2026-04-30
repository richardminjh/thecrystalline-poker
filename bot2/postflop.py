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

    Returns a Range (dict[hand_key, weight]) representing villain's
    estimated holdings based on their preflop action sequence.
    """
    if not ctx.tagged_log:
        return assume_villain_open_range("BTN")  # safe default

    # Determine villain's position (used as fallback if profile unreliable)
    opp_seat = ctx.primary_opponent
    if opp_seat is not None:
        from .context import _seat_to_position
        villain_pos = _seat_to_position(opp_seat, ctx.dealer_seat, ctx.n_players)
    else:
        villain_pos = "BTN"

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
    stat_tracker=None,
    rng: random.Random | None = None,
) -> Decision:
    """Return a Decision for the postflop spot described by ctx.

    Layered architecture:
      1. Baseline policy (range-aware equity-driven)
      2. Pattern-driven deviations (override based on opponent type)
      3. Multi-street commitment cap (override regardless of opponent)
    """
    rand = rng if rng is not None else random

    # Compute equity vs estimated villain range
    villain_range = _estimate_villain_range(ctx, opp_profile)
    iters = _iters_for_street(ctx.street)
    eq = equity_vs_range(ctx.hole, ctx.board, villain_range, iters=iters)

    # Multiway discount
    if len(ctx.active_opponents) >= 2:
        eq = eq * 0.85

    texture = _board_texture(ctx.board)
    spr_class = _spr_class(ctx.spr)
    deviations = _collect_deviations(ctx, opp_profile, stat_tracker)

    # ---- Baseline decision ----
    if not ctx.can_check:
        decision = _facing_bet_decision(ctx, eq, texture, spr_class, rand, deviations)
    else:
        decision = _checked_to_decision(ctx, eq, texture, spr_class, rand, deviations)

    # ---- Apply BB-defense one-pair cap before generic caps ----
    decision = _apply_bb_defense_commitment_cap(decision, ctx, eq)

    # ---- Apply multi-street commitment cap (strict defense) ----
    decision = _apply_commitment_cap(decision, ctx, eq)

    return decision


def _facing_bet_decision(ctx: HandContext, eq: float, texture: dict,
                         spr_class: str, rand: random.Random,
                         deviations: list | None = None) -> Decision:
    """We have to act facing a bet. Compute pot odds vs equity."""
    pot = ctx.pot
    owed = ctx.owed

    if owed <= 0:
        return Decision(kind="check")
    if ctx.street == "river":
        return _river_facing_bet_decision(ctx, eq, deviations or [])

    pot_odds = owed / (pot + owed)
    realisation = REALISATION_OOP if ctx.position in ("SB", "BB", "UTG") else REALISATION_DEFAULT
    needed_eq = pot_odds / realisation

    # ---- Very strong: raise for value ----
    if eq >= 0.80:
        return Decision(kind="raise", size_frac=SIZE_VALUE_LARGE, intent="value")

    # ---- Strong: usually raise on the right SPR, otherwise call ----
    if eq >= 0.70:
        if spr_class == "low":
            return Decision(kind="raise", size_frac=SIZE_VALUE_STANDARD, intent="commit")
        if spr_class == "medium":
            return Decision(kind="raise", size_frac=SIZE_VALUE_STANDARD, intent="value")
        if rand.random() < 0.5:
            return Decision(kind="raise", size_frac=SIZE_VALUE_SMALL, intent="value")
        return Decision(kind="call", intent="value")

    # ---- Decent: call if pot odds work ----
    if eq >= needed_eq + 0.10:
        return Decision(kind="call", intent="value")

    if eq >= needed_eq:
        return Decision(kind="call", intent="thin_value")

    # ---- Bluff-raise on wet boards with some equity ----
    if (eq >= 0.30 and texture.get("wet")
            and rand.random() < BLUFF_FREQ_RAISE):
        return Decision(kind="raise", size_frac=SIZE_BLUFF_WET, intent="bluff")

    # ---- Otherwise fold ----
    return Decision(kind="fold")


def _checked_to_decision(ctx: HandContext, eq: float, texture: dict,
                         spr_class: str, rand: random.Random,
                         deviations: list | None = None) -> Decision:
    """Action is on us with the option to check. Decide bet vs check."""
    deviations = deviations or []
    if ctx.street == "river":
        return _checked_to_river_decision(ctx, eq, texture, deviations, rand)
    probe = _bb_limp_probe_decision(ctx, eq, texture, rand)
    if probe is not None:
        return probe

    # ---- Very strong: bet large for value ----
    if eq >= 0.80:
        size = SIZE_VALUE_LARGE
        return Decision(kind="bet", size_frac=size, intent="value")

    # ---- Strong: standard value bet ----
    if eq >= 0.65:
        size = SIZE_VALUE_STANDARD
        return Decision(kind="bet", size_frac=size, intent="value")

    # ---- Marginal-strong: thin value or check ----
    thin_threshold = _thin_value_threshold(ctx, deviations)
    if eq >= thin_threshold:
        if _uses_exploit_thin_value(deviations) and len(ctx.active_opponents) < 2:
            return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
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
        bluff_freq = _cbet_bluff_frequency(ctx, texture, deviations, eq)
        if rand.random() < bluff_freq:
            size = SIZE_BLUFF_DRY if texture.get("dry") else SIZE_BLUFF_WET
            return Decision(kind="bet", size_frac=size, intent="bluff")

    # ---- Default: check ----
    return Decision(kind="check")


def _bb_limp_probe_decision(
    ctx: HandContext,
    eq: float,
    texture: dict,
    rand: random.Random,
) -> Decision | None:
    """Probe selectively from BB after SB limps and checks postflop."""
    if ctx.position != "BB" or ctx.street not in ("flop", "turn"):
        return None
    if len(ctx.active_opponents) != 1 or not ctx.can_check:
        return None
    if not _is_limped_bb_pot(ctx):
        return None
    if ctx.street == "flop":
        if eq >= 0.55:
            return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
        if texture.get("dry") and eq >= 0.33 and rand.random() < 0.55:
            return Decision(kind="bet", size_frac=SIZE_BLUFF_DRY, intent="probe")
    if ctx.street == "turn":
        if eq >= 0.58:
            return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
        if texture.get("dry") and eq >= 0.40 and rand.random() < 0.35:
            return Decision(kind="bet", size_frac=SIZE_BLUFF_DRY, intent="probe")
    return None


def _is_limped_bb_pot(ctx: HandContext) -> bool:
    """True when no one raised preflop and we checked BB after at least one limp."""
    preflop = [a for a in ctx.tagged_log if a.get("street") == "preflop"]
    if any(a.get("action") in ("raise", "all_in") for a in preflop):
        return False
    saw_limp = any(
        a.get("seat") != ctx.my_seat and a.get("action") == "call"
        for a in preflop
    )
    bb_checked = any(
        a.get("seat") == ctx.my_seat and a.get("action") == "check"
        for a in preflop
    )
    return saw_limp and bb_checked


def _collect_deviations(ctx: HandContext, opp_profile=None, stat_tracker=None) -> list:
    """Collect pattern-driven deviations for the primary opponent."""
    if ctx.primary_opponent is None:
        return []

    from .opponent.exploit import deviations_for_opponent
    from .opponent.patterns import detect_patterns

    deviations = []
    if stat_tracker is not None:
        counts = getattr(stat_tracker, "seat_counts", {}).get(ctx.primary_opponent)
        if counts is not None:
            deviations.extend(deviations_for_opponent(detect_patterns(counts)))
    if opp_profile is not None:
        deviations.extend(_deviations_from_profile(opp_profile))
    if not deviations:
        return []

    best_by_kind = {}
    for dev in deviations:
        existing = best_by_kind.get(dev.kind)
        if existing is None or dev.confidence > existing.confidence:
            best_by_kind[dev.kind] = dev
    return list(best_by_kind.values())


def _has_dev(deviations: list, kind: str) -> bool:
    return any(getattr(d, "kind", None) == kind for d in deviations)


def _thin_value_threshold(ctx: HandContext, deviations: list) -> float:
    """Equity needed to value bet when checked to."""
    if len(ctx.active_opponents) >= 2:
        return 0.64
    if _uses_exploit_thin_value(deviations):
        return 0.52
    return 0.55


def _uses_exploit_thin_value(deviations: list) -> bool:
    from .opponent.exploit import (
        DEV_FOLD_TO_PASSIVE_AGGRESSION,
        DEV_VALUE_BET_THINNER,
    )

    return (
        _has_dev(deviations, DEV_VALUE_BET_THINNER)
        or _has_dev(deviations, DEV_FOLD_TO_PASSIVE_AGGRESSION)
    )


def _cbet_bluff_frequency(ctx: HandContext, texture: dict, deviations: list, eq: float) -> float:
    """Exploit folds/passive checkers with more c-bets, still capped by equity."""
    from .opponent.exploit import (
        DEV_BLUFF_MORE_CBETS,
        DEV_FOLD_TO_PASSIVE_AGGRESSION,
        DEV_VALUE_BET_THINNER,
    )

    if _has_dev(deviations, DEV_VALUE_BET_THINNER):
        return 0.0

    freq = BLUFF_FREQ_DRY_CBET if texture.get("dry") else BLUFF_FREQ_WET_CBET
    if _has_dev(deviations, DEV_BLUFF_MORE_CBETS):
        freq += 0.20 if texture.get("dry") else 0.12
    if _has_dev(deviations, DEV_FOLD_TO_PASSIVE_AGGRESSION):
        freq += 0.10
    if len(ctx.active_opponents) >= 2:
        freq *= 0.60
    if eq < 0.20:
        freq *= 0.5
    return min(freq, 0.75)


def _checked_to_river_decision(
    ctx: HandContext,
    eq: float,
    texture: dict,
    deviations: list,
    rand: random.Random,
) -> Decision:
    """River checked-to policy: value tighter multiway, thinner HU vs passives."""
    from .opponent.exploit import (
        DEV_BLUFF_MORE_CBETS,
        DEV_FOLD_TO_PASSIVE_AGGRESSION,
        DEV_VALUE_BET_THINNER,
    )

    multiway = len(ctx.active_opponents) >= 2
    if multiway:
        if eq >= 0.80:
            return Decision(kind="bet", size_frac=SIZE_VALUE_STANDARD, intent="value")
        if eq >= 0.72:
            return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
        return Decision(kind="check")

    exploit_value = (
        _has_dev(deviations, DEV_VALUE_BET_THINNER)
        or _has_dev(deviations, DEV_FOLD_TO_PASSIVE_AGGRESSION)
    )
    if eq >= 0.80:
        return Decision(kind="bet", size_frac=SIZE_VALUE_LARGE, intent="value")
    if eq >= 0.65:
        return Decision(kind="bet", size_frac=SIZE_VALUE_STANDARD, intent="value")
    if exploit_value and eq >= 0.52:
        return Decision(kind="bet", size_frac=SIZE_VALUE_SMALL, intent="thin_value")
    if (
        ctx.is_aggressor
        and _has_dev(deviations, DEV_BLUFF_MORE_CBETS)
        and eq < 0.35
        and rand.random() < (0.28 if texture.get("dry") or texture.get("paired") else 0.16)
    ):
        return Decision(kind="bet", size_frac=SIZE_BLUFF_DRY, intent="bluff")
    return Decision(kind="check")


def _river_facing_bet_decision(ctx: HandContext, eq: float, deviations: list) -> Decision:
    """River defense: value raise strong hands, call less often versus large bets."""
    from .opponent.exploit import (
        DEV_FOLD_MARGINAL_TO_BARRELS,
        DEV_FOLD_TO_PASSIVE_AGGRESSION,
    )

    owed = ctx.owed
    pot = ctx.pot
    if owed <= 0:
        return Decision(kind="check")

    pot_odds = owed / max(pot + owed, 1)
    bet_frac = owed / max(pot, 1)
    passive_aggression = _has_dev(deviations, DEV_FOLD_TO_PASSIVE_AGGRESSION)
    barreler = _has_dev(deviations, DEV_FOLD_MARGINAL_TO_BARRELS)
    buffer = 0.10 if passive_aggression else 0.05
    if barreler:
        buffer = max(0.02, buffer - 0.03)

    if eq >= 0.82 and not passive_aggression:
        return Decision(kind="raise", size_frac=SIZE_VALUE_SMALL, intent="value")
    if eq >= 0.70:
        return Decision(kind="call", intent="value")
    if bet_frac >= 0.65 and eq < 0.58:
        return Decision(kind="fold")
    if passive_aggression and (eq < 0.62 or _hand_is_marginal_pair(ctx)):
        if not _has_set(ctx):
            return Decision(kind="fold", intent="dev_fold_to_passive_river")
    if eq >= pot_odds + buffer:
        return Decision(kind="call", intent="thin_value")
    return Decision(kind="fold")

# ----------------------------------------------------------------------------
# Multi-street commitment cap (strict defense)
# ----------------------------------------------------------------------------

# Stack fraction thresholds. If we've put in more than this much of our
# starting stack on postflop streets and our hand is below the equity
# bucket, we cap further commitment.
_CAP_MARGINAL_PAIR_THRESHOLD = 0.30   # 30% of starting stack
_CAP_WEAK_HAND_THRESHOLD = 0.35       # 35% of starting stack
_STARTING_STACK = 10000

# Hand classes considered "marginal pairs" — pocket pairs below TT
_MARGINAL_PAIRS = {"22", "33", "44", "55", "66", "77", "88", "99"}

# Equity threshold below which a hand is "weak"
_WEAK_HAND_EQUITY = 0.50
_RANK_ORDER = "23456789TJQKA"
_RANK_INDEX = {r: i for i, r in enumerate(_RANK_ORDER)}


def _hand_starting_stack(ctx: HandContext) -> int:
    """Estimate our stack at the start of THIS hand.

    = current stack + chips we've put into the pot this hand
    = ctx.my_stack + (our share of pot)

    Our share of pot: in HU it's ~half the pot; multiway it's pot / n_active.
    We add my_bet_this_street to capture current-street unpaid contribution.
    """
    pot = ctx.pot
    n_in = max(2, 1 + len(ctx.active_opponents))
    estimated_share = pot // n_in + ctx.my_bet_this_street
    return ctx.my_stack + estimated_share


def _committed_fraction(ctx: HandContext) -> float:
    """Fraction of THIS HAND's starting stack that we've committed."""
    starting = _hand_starting_stack(ctx)
    if starting <= 0:
        return 0.0
    committed = starting - ctx.my_stack
    return committed / starting


def _commit_fraction_after_call(ctx: HandContext) -> float:
    """Estimated committed fraction if we call the current bet."""
    starting = _hand_starting_stack(ctx)
    if starting <= 0:
        return 0.0
    stack_after_call = max(0, ctx.my_stack - max(ctx.owed, 0))
    return (starting - stack_after_call) / starting


def _apply_bb_defense_commitment_cap(decision: Decision, ctx: HandContext, eq: float) -> Decision:
    """Avoid stacking off one-pair hands after defending BB versus a raise."""
    if ctx.position != "BB":
        return decision
    if ctx.street not in ("flop", "turn"):
        return decision
    if ctx.can_check or ctx.owed <= 0:
        return decision
    if decision.kind not in ("call", "raise", "all_in", "shove"):
        return decision
    if not _bb_defended_by_calling_raise(ctx):
        return decision
    if not _is_one_pair_or_overpair_only(ctx):
        return decision
    if eq >= 0.78:
        return decision

    bet_frac = ctx.owed / max(ctx.pot, 1)
    commit_after_call = _commit_fraction_after_call(ctx)
    threshold = 0.38 if ctx.street == "flop" else 0.32
    if commit_after_call >= threshold or bet_frac >= 0.45:
        return Decision(kind="fold", intent="cap_bb_defense_one_pair")
    return decision


def _bb_defended_by_calling_raise(ctx: HandContext) -> bool:
    """True when hero's first non-blind preflop action was a call after a raise."""
    preflop = [a for a in ctx.tagged_log if a.get("street") == "preflop"]
    saw_raise = False
    for action in preflop:
        act = action.get("action")
        seat = action.get("seat")
        if seat == ctx.my_seat and act not in ("small_blind", "big_blind"):
            return act == "call" and saw_raise
        if act in ("raise", "all_in"):
            saw_raise = True
    return False


def _is_one_pair_or_overpair_only(ctx: HandContext) -> bool:
    return _made_hand_class(ctx) in ("one_pair", "top_pair", "overpair")


def _made_hand_class(ctx: HandContext) -> str:
    """Coarse made-hand class from visible cards."""
    cards = list(ctx.hole) + list(ctx.board)
    ranks = [c[0] for c in cards if c]
    if not ranks or len(ctx.hole) != 2:
        return "unknown"

    counts = {rank: ranks.count(rank) for rank in set(ranks)}
    pairs_or_better = [rank for rank, count in counts.items() if count >= 2]
    max_count = max(counts.values())
    if max_count >= 3:
        return "trips_plus"
    if len(pairs_or_better) >= 2:
        return "two_pair"
    if max_count < 2:
        return "air"

    hole_ranks = [c[0] for c in ctx.hole]
    board_ranks = [c[0] for c in ctx.board]
    if len(hole_ranks) == 2 and hole_ranks[0] == hole_ranks[1]:
        board_idx = [_RANK_INDEX.get(rank, -1) for rank in board_ranks]
        pair_idx = _RANK_INDEX.get(hole_ranks[0], -1)
        if board_idx and pair_idx > max(board_idx):
            return "overpair"
    if board_ranks:
        top_board = max(board_ranks, key=lambda rank: _RANK_INDEX.get(rank, -1))
        if top_board in hole_ranks:
            return "top_pair"
    return "one_pair"


def _apply_commitment_cap(decision: Decision, ctx: HandContext, eq: float) -> Decision:
    """Strict cap: prevent stacking off with marginal hands postflop.

    Fires only on turn or river, only when facing aggression, and only when:
      - hand is a marginal pocket pair AND committed > 30%, OR
      - equity is below 0.50 AND committed > 35%

    Now uses per-hand starting stack (not global constant) so it works
    mid-tournament when stacks have drifted.
    """
    if ctx.street not in ("turn", "river"):
        return decision
    if ctx.can_check or ctx.owed <= 0:
        return decision
    if decision.kind not in ("call", "raise", "bet", "all_in", "shove"):
        return decision

    committed_frac = _committed_fraction(ctx)

    if _hand_is_marginal_pair(ctx) and committed_frac > _CAP_MARGINAL_PAIR_THRESHOLD:
        if not _has_set(ctx):
            return Decision(kind="fold", intent="cap_marginal_pair")

    if eq < _WEAK_HAND_EQUITY and committed_frac > _CAP_WEAK_HAND_THRESHOLD:
        return Decision(kind="fold", intent="cap_weak_hand")

    return decision


def _hand_is_marginal_pair(ctx: HandContext) -> bool:
    """Hole cards form a pocket pair below TT."""
    from .ranges import hand_key
    return hand_key(ctx.hole) in _MARGINAL_PAIRS


def _has_set(ctx: HandContext) -> bool:
    """Do we have a pocket pair that matches a board card (= set)?"""
    if len(ctx.hole) != 2:
        return False
    if ctx.hole[0][0] != ctx.hole[1][0]:
        return False  # not a pocket pair
    pair_rank = ctx.hole[0][0]
    return any(c[0] == pair_rank for c in ctx.board)


# ----------------------------------------------------------------------------
# Exploit deviations (pattern-driven)
# ----------------------------------------------------------------------------

def _apply_deviations(
    decision: Decision,
    ctx: HandContext,
    opp_profile,
    profile_table,
    eq: float,
    rand,
) -> Decision:
    """Apply pattern-driven deviations from the baseline decision.

    Currently implemented:
      - DEV_FOLD_MARGINAL_TO_BARRELS: fold marginal made hands vs barrels
    """
    if profile_table is None or ctx.primary_opponent is None:
        return decision

    # Get patterns for the primary opponent
    from .opponent.exploit import (
        deviations_for_opponent,
        has_deviation,
        DEV_FOLD_MARGINAL_TO_BARRELS,
    )

    # Find the seat counts for primary opponent
    # profile_table.profiles is keyed by seat; we need the underlying counts
    # so we re-fetch from the tracker — but we don't have the tracker here.
    # Instead, accept the profile and re-run pattern detection on the
    # implied counts. Hacky but works: we reconstruct counts from profile.
    #
    # Cleaner: pass tracker to postflop_action. Doing that.
    # For now: skip if we can't easily get counts.
    if opp_profile is None:
        return decision

    # We need access to raw counts. Add a tracker argument up the call
    # chain. For minimal change: pass `profile_table` which carries seat
    # counts via a side channel — but it doesn't currently. Workaround:
    # compute deviations using only the profile's frequency estimates as
    # a *proxy* for pattern detection. We re-derive patterns from profile
    # here using the same thresholds.
    deviations = _deviations_from_profile(opp_profile)

    if has_deviation(deviations, DEV_FOLD_MARGINAL_TO_BARRELS):
        # We're vs a multi-street barreler. On turn or river facing a bet,
        # fold marginal made hands (eq < 0.55) and any pair below TT.
        if ctx.street in ("turn", "river") and not ctx.can_check:
            if decision.kind in ("call", "raise", "bet"):
                if eq < 0.55 or _hand_is_marginal_pair(ctx):
                    if not _has_set(ctx):
                        return Decision(kind="fold", intent="dev_fold_to_barrel")

    return decision


def _deviations_from_profile(opp_profile):
    """Approximate deviations using profile estimates (no tracker access).

    This is a temporary shortcut while we figure out how to plumb the
    tracker through to postflop. We map profile estimates back to the
    most-likely patterns:
      - high turn-bet inferred from high aggression + reliable cbet
      - tight 3-bet from low three_bet posterior
    """
    from .opponent.exploit import Deviation, DEV_FOLD_MARGINAL_TO_BARRELS

    devs = []
    # Heuristic: if cbet is high AND aggression is high AND both reliable,
    # we treat them as a multi-street barreler.
    if (
        opp_profile.cbet_reliable
        and opp_profile.aggression_reliable
        and opp_profile.cbet > 0.80
        and opp_profile.aggression_factor > 0.55
    ):
        devs.append(Deviation(
            kind=DEV_FOLD_MARGINAL_TO_BARRELS,
            confidence=min(opp_profile.cbet, opp_profile.aggression_factor),
            pattern_name="profile_proxy",
        ))

    return devs
