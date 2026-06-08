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

from .context import HandContext, BIG_BLIND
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

    # ---- Finals-safe pressure caps ----
    decision = _apply_finals_flop_raise_war_cap(decision, ctx, eq, texture)
    decision = _apply_finals_turn_river_risk_cap(decision, ctx, eq, texture)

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
# Finals turn/river risk cap
# ----------------------------------------------------------------------------

_FINALS_RISK_ACTIONS = {"call", "bet", "raise", "all_in", "shove"}
_FINALS_AGGRESSIVE_ACTIONS = {"bet", "raise", "all_in"}


def _apply_finals_flop_raise_war_cap(
    decision: Decision,
    ctx: HandContext,
    eq: float,
    texture: dict,
) -> Decision:
    """Rejected optimization hook.

    Paired A/B showed flop one-pair raise-war caps removed too many large
    winning hands, especially top pair plus redraws against over-aggressive
    opponents. Finals discipline starts on turn/river where pressure is more
    credible and ranges are more polarized.
    """
    return decision


def _apply_finals_turn_river_risk_cap(
    decision: Decision,
    ctx: HandContext,
    eq: float,
    texture: dict,
) -> Decision:
    """Finals-safe cap for turn/river stack-risk spots.

    The cap is deliberately narrow: it never changes preflop/flop decisions,
    and it only touches hands that are vulnerable to very credible turn/river
    pressure or to boards where one card completes obvious nutted hands.
    """
    if ctx.street not in ("turn", "river"):
        return decision
    if decision.kind not in _FINALS_RISK_ACTIONS:
        return decision

    profile = _finals_hand_profile(ctx)
    danger = _finals_board_danger(ctx)
    pressure = _finals_pressure(ctx)
    reason = _finals_cap_reason(profile, danger, pressure, decision, ctx, eq)
    if reason is None:
        return decision

    if ctx.can_check or ctx.owed <= 0:
        # Do not suppress ordinary thin/value bets just because the board is
        # mildly awkward. Checked-to caps are only for obvious danger boards or
        # explicit stack-commit decisions.
        if (
            decision.kind in ("bet", "raise", "all_in", "shove")
            and (
                reason in {"four_flush", "four_flush_set", "connected_trips", "straight_pressure"}
                or reason == "prior_street_showdown"
                or _decision_commits_stack(decision)
            )
        ):
            return Decision(kind="check", intent=f"cap_finals_{reason}_checked_to")
        return decision

    if decision.kind in ("bet", "raise", "all_in", "shove"):
        if _finals_small_price(ctx, pressure):
            return Decision(kind="call", intent=f"cap_finals_{reason}_call_only")
        return Decision(kind="fold", intent=f"cap_finals_{reason}")

    if _finals_must_fold(profile, danger, pressure, decision, ctx):
        return Decision(kind="fold", intent=f"cap_finals_{reason}")

    return decision


def _finals_cap_reason(
    profile: dict,
    danger: dict,
    pressure: dict,
    decision: Decision,
    ctx: HandContext,
    eq: float,
) -> str | None:
    """Return a short reason if this hand should be capped."""
    made = profile["made"]
    if profile["full_house_plus"] or profile["has_flush"]:
        return None

    # On a four-flush board, strong non-flush hands are not stack-off hands.
    if danger["four_flush"] and made in {
        "straight",
        "set",
        "trips",
        "true_two_pair",
        "board_assisted_two_pair",
        "pocket_pair_board_pair",
        "pocket_pair_double_paired_board",
        "overpair_board_pair",
        "top_pair_strong_kicker",
        "top_pair_medium_kicker",
        "top_pair_weak_kicker",
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
        "overpair",
    }:
        if pressure["large"] or pressure["extreme"] or _decision_commits_stack(decision):
            return "four_flush"
        if decision.kind in ("bet", "raise", "all_in", "shove"):
            return "four_flush"

    # A high equity bucket is not enough to justify calling off when the line is
    # terminal and the board gives villain obvious value raises.
    if _finals_terminal_marginal_calloff(profile, danger, pressure, ctx):
        return "terminal_marginal_calloff"

    if _finals_multiway_terminal_pressure(made, pressure, ctx):
        return "multiway_terminal_one_pair"

    if _finals_three_bet_dominated_ace_pressure(made, danger, pressure, ctx):
        return "three_bet_dominated_ace"

    if _finals_paired_board_one_pair_extreme_pressure(made, danger, pressure, ctx):
        return "paired_board_pressure"

    if _finals_four_straight_non_nut_pressure(made, danger, pressure, ctx):
        return "four_straight_non_nut"

    if _finals_turn_connected_overpair_pressure(made, danger, pressure, ctx):
        return "turn_connected_overpair"

    if _finals_paired_board_weak_top_pair_large_pressure(made, danger, pressure, ctx):
        return "paired_board_pressure"

    if _finals_river_marginal_barrel_pressure(made, pressure, ctx):
        return "river_marginal_barrel"

    if _finals_turn_raise_war_marginal_showdown(made, pressure, ctx):
        return "turn_raise_war_marginal_showdown"

    if _finals_checked_to_prior_street_showdown(made, danger, decision, ctx):
        return "prior_street_showdown"

    if _finals_preserve_high_equity_river_continue(made, danger, pressure, ctx, eq):
        return None

    if _finals_connected_top_pair_pressure(made, danger, pressure, ctx):
        return "connected_top_pair_pressure"

    if _finals_turn_top_pair_weak_pressure(made, pressure, ctx):
        return "turn_top_pair_weak_pressure"

    # Board-paired "two pair" is often a bluff-catcher, but A/B showed broad
    # river overfolds give up too much value. Only cap terminal or huge-price
    # call-offs.
    if made in {
        "board_assisted_two_pair",
        "pocket_pair_board_pair",
        "pocket_pair_double_paired_board",
        "board_two_pair_only",
    }:
        if pressure["terminal_non_forced"]:
            return "board_assisted_two_pair"
        if pressure["stack_risk"] and eq < 0.62:
            return "board_assisted_two_pair"
        if pressure["price_large"] and pressure["stack_frac"] >= 0.65:
            return "board_assisted_two_pair"

    # Big pocket pairs on a single low-paired board are still real value hands.
    # Only cap them when the board is also heavily connected.
    if made == "overpair_board_pair":
        if _finals_premium_overpair_rank_idx(ctx) >= _RANK_INDEX["Q"] and not danger["four_flush"]:
            return None
        if pressure["stack_risk"] and eq < 0.62:
            return "board_assisted_two_pair"
        if danger["three_connected"] and pressure["terminal_non_forced"]:
            return "board_assisted_two_pair"

    # Top pair/overpair on paired boards becomes fragile to serious pressure,
    # but only when the equity bucket is not strong enough to justify the
    # stack-off. This preserves the profitable paired-board bluff-catches that
    # showed up repeatedly in A/B.
    if made in {
        "top_pair_weak_kicker",
        "top_pair_medium_kicker",
        "top_pair_strong_kicker",
        "overpair",
    }:
        if (
            danger["paired"]
            and eq < 0.65
            and (
                pressure["terminal_non_forced"]
                or pressure["price_large"]
                or pressure["stack_risk"]
                or pressure["second_raise"]
            )
        ):
            if (
                ctx.street == "turn"
                and decision.kind in ("bet", "raise")
                and not pressure["large"]
                and not pressure["second_raise"]
                and not pressure["jam"]
                and pressure["commit_after"] < 0.40
            ):
                return None
            return "paired_board_pressure"

    if made in {"second_pair", "weak_pair", "board_pair_only", "underpair", "high_card"}:
        if pressure["terminal_non_forced"] and (
            pressure["price_large"] or pressure["stack_risk"] or danger["paired"] or danger["super_connected"]
        ):
            return "marginal_showdown"
        if pressure["price_large"] and pressure["stack_frac"] >= 0.65 and eq < 0.58:
            return "marginal_showdown"

    # Trips that are not a set/full house are vulnerable on boards where a
    # single card makes many straights. Sets remain uncapped unless four-flush.
    if made == "trips" and danger["super_connected"] and (
        pressure["terminal_non_forced"] or pressure["large"] or pressure["second_raise"]
    ):
        return "connected_trips"

    if made == "set" and danger["four_flush"] and (pressure["large"] or pressure["extreme"]):
        return "four_flush_set"

    return None


def _finals_preserve_high_equity_river_continue(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
    eq: float,
) -> bool:
    if ctx.street != "river" or eq < 0.70:
        return False
    if pressure["bet_frac"] >= 0.50 or pressure["multi_street"]:
        return False
    if pressure.get("terminal_non_forced"):
        return False
    if danger["four_flush"] or danger["super_connected"]:
        return False
    return made in {
        "top_pair_strong_kicker",
        "top_pair_medium_kicker",
        "overpair_board_pair",
        "pocket_pair_board_pair",
        "board_assisted_two_pair",
        "second_pair",
    }


def _finals_must_fold(
    profile: dict,
    danger: dict,
    pressure: dict,
    decision: Decision,
    ctx: HandContext,
) -> bool:
    if profile["made"] == "pocket_pair_double_paired_board" and ctx.street == "river":
        return pressure["large"] or pressure["second_raise"] or pressure["jam"]
    if decision.kind == "call" and _finals_small_price(ctx, pressure):
        return False
    if decision.kind == "call" and _finals_connected_top_pair_pressure(profile["made"], danger, pressure, ctx):
        return True
    if profile["made"] in {"top_pair_weak_kicker", "top_pair_medium_kicker"} and danger["paired"]:
        return pressure["large"] or pressure["second_raise"] or pressure["terminal_non_forced"]
    if pressure.get("terminal_non_forced"):
        return True
    if pressure["extreme"] or pressure["second_raise"] or pressure["jam"]:
        return True
    if ctx.street == "river" and pressure["large"]:
        return True
    if danger["four_flush"] and pressure["large"]:
        return True
    if profile["made"] in {"second_pair", "weak_pair", "board_pair_only", "underpair", "high_card"}:
        return pressure["large"] or ctx.street == "river"
    return False


def _decision_commits_stack(decision: Decision) -> bool:
    return decision.kind in ("all_in", "shove") or decision.intent == "commit"


def _finals_small_price(ctx: HandContext, pressure: dict) -> bool:
    if ctx.owed <= 0 or pressure.get("price_large"):
        return False
    if pressure.get("large") or pressure.get("stack_risk"):
        return False
    if pressure.get("terminal_non_forced"):
        return False
    bet_frac = _effective_owed(ctx) / max(ctx.pot, 1)
    threshold = 0.50 if ctx.street == "river" else 0.45
    return bet_frac < 0.30 and pressure["commit_after"] < 0.35 if pressure.get("extreme") else bet_frac <= threshold


def _finals_pressure(ctx: HandContext) -> dict:
    street_actions = [a for a in ctx.tagged_log if a.get("street") == ctx.street]
    last_aggressive = _last_opponent_aggressive_action(ctx)
    last_action = _last_non_blind_action(ctx)
    effective_owed = _effective_owed(ctx)
    bet_frac = effective_owed / max(ctx.pot, 1) if effective_owed > 0 else 0.0
    commit_after = _commit_fraction_after_call(ctx)
    jam = bool(last_aggressive and last_aggressive.get("action") == "all_in")

    opp_aggs = [
        a for a in street_actions
        if a.get("seat") != ctx.my_seat and a.get("action") in _FINALS_AGGRESSIVE_ACTIONS
    ]
    hero_aggs = [
        a for a in street_actions
        if a.get("seat") == ctx.my_seat and a.get("action") in _FINALS_AGGRESSIVE_ACTIONS
    ]
    last_is_opp_agg = (
        last_action is not None
        and last_action.get("seat") != ctx.my_seat
        and last_action.get("action") in _FINALS_AGGRESSIVE_ACTIONS
    )
    stack_frac = effective_owed / max(ctx.my_stack, 1) if effective_owed > 0 else 0.0
    terminal_risk = bool(effective_owed > 0 and ctx.my_stack > 0 and effective_owed >= ctx.my_stack)
    forced_short = terminal_risk and (ctx.my_stack / max(BIG_BLIND, 1)) <= 8.0
    price_large = bet_frac >= (0.45 if ctx.street == "river" else 0.55)
    stack_risk = stack_frac >= 0.65 and bet_frac >= 0.35
    meaningful_raise = bet_frac >= 0.55 or stack_frac >= 0.65 or commit_after >= 0.50
    second_raise = (
        len(opp_aggs) >= 2 or (last_is_opp_agg and bool(hero_aggs))
    ) and meaningful_raise
    opp_raise_after_hero_bet = last_is_opp_agg and bool(hero_aggs)
    multi_street = _opponent_aggressive_on_prior_street(ctx) and last_is_opp_agg
    large = price_large or stack_risk
    jam = jam and large
    extreme = second_raise or jam or (large and multi_street)
    return {
        "bet_frac": bet_frac,
        "effective_owed": effective_owed,
        "commit_after": commit_after,
        "stack_frac": stack_frac,
        "terminal_risk": terminal_risk,
        "forced_short": forced_short,
        "terminal_non_forced": terminal_risk and not forced_short,
        "price_large": price_large,
        "stack_risk": stack_risk,
        "large": large,
        "jam": jam,
        "second_raise": second_raise,
        "opp_raise_after_hero_bet": opp_raise_after_hero_bet,
        "multi_street": multi_street,
        "extreme": extreme,
    }


def _last_non_blind_action(ctx: HandContext) -> dict | None:
    for action in reversed(ctx.tagged_log):
        if action.get("action") not in ("small_blind", "big_blind"):
            return action
    return None


def _effective_owed(ctx: HandContext) -> int:
    if ctx.owed <= 0:
        return 0
    if ctx.my_stack > 0:
        return min(ctx.owed, ctx.my_stack)
    return ctx.owed


def _last_opponent_aggressive_action(ctx: HandContext) -> dict | None:
    for action in reversed(ctx.tagged_log):
        if action.get("seat") == ctx.my_seat:
            continue
        if action.get("action") in _FINALS_AGGRESSIVE_ACTIONS:
            return action
    return None


def _opponent_aggressive_on_prior_street(ctx: HandContext) -> bool:
    order = {"flop": 0, "turn": 1, "river": 2}
    current = order.get(ctx.street)
    if current is None:
        return False
    for action in ctx.tagged_log:
        street = action.get("street")
        if order.get(street, 99) >= current:
            continue
        if action.get("seat") != ctx.my_seat and action.get("action") in _FINALS_AGGRESSIVE_ACTIONS:
            return True
    return False


def _finals_board_danger(ctx: HandContext) -> dict:
    board_ranks = [c[0] for c in ctx.board]
    board_suits = [c[1] for c in ctx.board]
    return {
        "paired": any(board_ranks.count(rank) >= 2 for rank in set(board_ranks)),
        "four_flush": any(board_suits.count(suit) >= 4 for suit in set(board_suits)),
        "super_connected": _has_four_to_straight(ctx.board),
        "three_connected": _has_run(_rank_values(ctx.board), length=3, span=3),
    }


_FINALS_ONE_PAIR_CLASSES = {
    "top_pair_weak_kicker",
    "top_pair_medium_kicker",
    "top_pair_strong_kicker",
    "overpair",
    "overpair_board_pair",
    "pocket_pair_board_pair",
    "pocket_pair_double_paired_board",
    "second_pair",
    "weak_pair",
    "board_pair_only",
    "underpair",
}


def _finals_connected_top_pair_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if danger["paired"] or danger["four_flush"]:
        return False
    connected = danger["three_connected"] or danger["super_connected"]
    if not connected:
        return False

    if made in {"top_pair_weak_kicker", "top_pair_medium_kicker"}:
        pair_idx = _finals_top_pair_rank_idx(ctx)
        if pair_idx >= _RANK_INDEX["Q"] and not danger["super_connected"]:
            return False
        return (
            pressure["second_raise"]
            or pressure["extreme"]
            or pressure["terminal_non_forced"]
            or (
                pressure["opp_raise_after_hero_bet"]
                and pressure["multi_street"]
                and (pressure["bet_frac"] >= 0.35 or pressure["commit_after"] >= 0.35)
            )
            or (
                pressure["multi_street"]
                and (pressure["large"] or pressure["bet_frac"] >= 0.35 or pressure["commit_after"] >= 0.35)
            )
        )

    if made == "top_pair_strong_kicker":
        return (
            danger["super_connected"]
            and (pressure["extreme"] or pressure["terminal_non_forced"])
            and (pressure["second_raise"] or pressure["multi_street"] or ctx.street == "river")
        )

    return False


def _finals_top_pair_rank_idx(ctx: HandContext) -> int:
    hole_ranks = [card[0] for card in ctx.hole if card]
    board_ranks = [card[0] for card in ctx.board if card]
    matches = [rank for rank in hole_ranks if rank in board_ranks]
    if not matches:
        return -1
    return max(_RANK_INDEX.get(rank, -1) for rank in matches)


def _finals_premium_overpair_rank_idx(ctx: HandContext) -> int:
    if len(ctx.hole) != 2:
        return -1
    ranks = [card[0] for card in ctx.hole if card]
    if len(ranks) != 2 or ranks[0] != ranks[1]:
        return -1
    board_ranks = [card[0] for card in ctx.board if card]
    if not board_ranks:
        return -1
    pair_idx = _RANK_INDEX.get(ranks[0], -1)
    top_board_idx = max(_RANK_INDEX.get(rank, -1) for rank in board_ranks)
    return pair_idx if pair_idx > top_board_idx else -1


def _finals_terminal_marginal_calloff(
    profile: dict,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if not pressure.get("terminal_non_forced"):
        return False

    made = profile["made"]
    if made in {
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
        "high_card",
        "board_assisted_two_pair",
        "pocket_pair_board_pair",
        "pocket_pair_double_paired_board",
        "board_two_pair_only",
    }:
        return True

    if made in {"top_pair_weak_kicker", "top_pair_medium_kicker"}:
        return danger["paired"] or danger["three_connected"] or danger["super_connected"] or pressure["multi_street"]

    if made == "top_pair_strong_kicker":
        return (danger["paired"] or danger["super_connected"]) and (
            pressure["multi_street"] or pressure["second_raise"] or ctx.street == "river"
        )

    if made == "trips":
        return danger["four_flush"] or danger["super_connected"]

    if made == "straight":
        return danger["four_flush"] or (danger["super_connected"] and pressure["extreme"])

    return False


def _finals_multiway_terminal_pressure(
    made: str,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street not in ("turn", "river"):
        return False
    if len(ctx.active_opponents) < 2:
        return False
    if not pressure["terminal_non_forced"]:
        return False
    return made in {
        "top_pair_weak_kicker",
        "top_pair_medium_kicker",
        "top_pair_strong_kicker",
        "overpair",
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
    }


def _finals_three_bet_dominated_ace_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "river":
        return False
    if ctx.n_preflop_raises < 2:
        return False
    if made not in {"top_pair_weak_kicker", "top_pair_medium_kicker"}:
        return False
    if _finals_top_pair_rank_idx(ctx) != _RANK_INDEX["A"]:
        return False
    if danger["four_flush"]:
        return False
    return pressure["terminal_non_forced"] or (
        pressure["large"] and (pressure["multi_street"] or pressure["jam"])
    )


def _finals_paired_board_one_pair_extreme_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "river" or not danger["paired"]:
        return False
    if made not in {
        "top_pair_weak_kicker",
        "top_pair_medium_kicker",
        "top_pair_strong_kicker",
        "overpair",
    }:
        return False
    if not pressure["price_large"]:
        return False
    return pressure["second_raise"] or pressure["multi_street"] or pressure["jam"] or pressure["stack_frac"] >= 0.55


def _finals_four_straight_non_nut_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "river" or not danger["super_connected"]:
        return False
    if made not in {
        "true_two_pair",
        "board_assisted_two_pair",
        "pocket_pair_board_pair",
        "pocket_pair_double_paired_board",
        "board_two_pair_only",
        "top_pair_strong_kicker",
        "top_pair_medium_kicker",
        "top_pair_weak_kicker",
        "overpair",
        "second_pair",
        "weak_pair",
    }:
        return False
    return (
        pressure["terminal_non_forced"]
        or pressure["second_raise"]
        or pressure["opp_raise_after_hero_bet"]
        or (pressure["large"] and pressure["multi_street"])
    )


def _finals_turn_connected_overpair_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "turn" or made != "overpair":
        return False
    if not (danger["three_connected"] or danger["super_connected"]):
        return False
    if danger["four_flush"]:
        return False
    if pressure["terminal_non_forced"]:
        return True
    return pressure["price_large"] and pressure["stack_frac"] >= 0.65


def _finals_paired_board_weak_top_pair_large_pressure(
    made: str,
    danger: dict,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street not in ("turn", "river") or not danger["paired"]:
        return False
    if made == "top_pair_weak_kicker":
        return (
            pressure["large"]
            or pressure["second_raise"]
            or pressure["terminal_non_forced"]
            or (
                pressure["opp_raise_after_hero_bet"]
                and (pressure["stack_frac"] >= 0.45 or pressure["commit_after"] >= 0.35)
            )
        )
    if made == "top_pair_medium_kicker":
        return (
            pressure["terminal_non_forced"]
            or pressure["second_raise"]
            or (pressure["extreme"] and pressure["stack_frac"] >= 0.45)
        )
    return False


def _finals_river_marginal_barrel_pressure(
    made: str,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "river":
        return False
    if made not in {
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
        "board_assisted_two_pair",
        "pocket_pair_board_pair",
        "board_two_pair_only",
    }:
        return False
    return (
        pressure["price_large"]
        and pressure["multi_street"]
        and pressure["stack_frac"] >= 0.35
    )


def _finals_turn_top_pair_weak_pressure(
    made: str,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "turn" or made != "top_pair_weak_kicker":
        return False
    if _finals_top_pair_rank_idx(ctx) >= _RANK_INDEX["A"]:
        return False
    if not pressure["opp_raise_after_hero_bet"]:
        return False
    return pressure["bet_frac"] >= 0.30 or pressure["commit_after"] >= 0.30


def _finals_turn_raise_war_marginal_showdown(
    made: str,
    pressure: dict,
    ctx: HandContext,
) -> bool:
    if ctx.street != "turn":
        return False
    if made not in {
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
        "high_card",
    }:
        return False
    if not pressure["opp_raise_after_hero_bet"]:
        return False

    credible_pressure = (
        pressure["second_raise"]
        or pressure["terminal_non_forced"]
        or pressure["multi_street"]
        or pressure["bet_frac"] >= 0.30
        or pressure["commit_after"] >= 0.35
    )
    if not credible_pressure:
        return False

    # These hands are showdown hands in finals raise-wars, not re-raise hands.
    return True


def _finals_checked_to_prior_street_showdown(
    made: str,
    danger: dict,
    decision: Decision,
    ctx: HandContext,
) -> bool:
    if ctx.street != "river" or not (ctx.can_check or ctx.owed <= 0):
        return False
    if decision.kind not in ("bet", "raise", "all_in", "shove"):
        return False
    if made not in {
        "top_pair_weak_kicker",
        "top_pair_medium_kicker",
        "second_pair",
        "weak_pair",
        "board_pair_only",
        "underpair",
        "high_card",
    }:
        return False
    if not _finals_prior_street_raise_pressure(ctx):
        return False
    if made in {"top_pair_weak_kicker", "top_pair_medium_kicker"}:
        return danger["paired"] or danger["three_connected"] or danger["super_connected"] or ctx.spr <= 0.75
    return True


def _finals_prior_street_raise_pressure(ctx: HandContext) -> bool:
    prior = {"turn": "flop", "river": "turn"}.get(ctx.street)
    if prior is None:
        return False

    street_actions = [a for a in ctx.tagged_log if a.get("street") == prior]
    if not street_actions:
        return False

    saw_hero_aggression = False
    opp_after_hero = False
    opp_aggs = 0
    hero_aggs = 0
    max_opp_amount = 0

    for action in street_actions:
        kind = action.get("action")
        if kind not in _FINALS_AGGRESSIVE_ACTIONS:
            continue
        if action.get("seat") == ctx.my_seat:
            saw_hero_aggression = True
            hero_aggs += 1
        else:
            opp_aggs += 1
            max_opp_amount = max(max_opp_amount, int(action.get("amount", 0) or 0))
            if saw_hero_aggression:
                opp_after_hero = True

    if not opp_after_hero:
        return False

    raise_war = opp_aggs >= 2 or (opp_aggs >= 1 and hero_aggs >= 2)
    low_spr = ctx.spr <= 0.75
    large_prior_raise = max_opp_amount >= max(2500, int(ctx.pot * 0.30))
    return raise_war or low_spr or large_prior_raise


def _finals_can_call_flop_one_pair(ctx: HandContext, pressure: dict, eq: float) -> bool:
    if pressure.get("terminal_non_forced"):
        return False
    if pressure["commit_after"] >= 0.35 or pressure["bet_frac"] >= 0.45:
        return False
    pot_odds = pressure["effective_owed"] / max(ctx.pot + pressure["effective_owed"], 1)
    return eq >= pot_odds + 0.08


def _finals_is_safe_dry_overpair(
    ctx: HandContext,
    made: str,
    danger: dict,
    texture: dict,
) -> bool:
    if made != "overpair":
        return False
    if danger["paired"] or danger["four_flush"] or danger["three_connected"] or danger["super_connected"]:
        return False
    if texture.get("wet") or texture.get("monotone") or texture.get("two_tone"):
        return False
    ranks = [card[0] for card in ctx.hole]
    if len(ranks) != 2 or ranks[0] != ranks[1]:
        return False
    return _RANK_INDEX.get(ranks[0], -1) >= _RANK_INDEX["Q"]


def _finals_hand_profile(ctx: HandContext) -> dict:
    """Classify the made hand with board-assisted-pair nuance."""
    hole = list(ctx.hole)
    board = list(ctx.board)
    cards = hole + board
    ranks = [c[0] for c in cards if c]
    board_ranks = [c[0] for c in board if c]
    if len(hole) != 2 or len(board) < 3:
        return {"made": "unknown", "full_house_plus": False, "has_flush": False}

    counts = {rank: ranks.count(rank) for rank in set(ranks)}
    board_counts = {rank: board_ranks.count(rank) for rank in set(board_ranks)}
    full_house_plus = _has_full_house_plus_from_counts(counts)
    has_flush = _has_flush(cards)
    if full_house_plus:
        made = "full_house_plus"
    elif has_flush:
        made = "flush"
    elif _has_straight(cards):
        made = "straight"
    elif _has_set(ctx):
        made = "set"
    elif max(counts.values()) >= 3:
        made = "trips"
    else:
        made = _finals_pair_class(hole, board, board_counts)
    return {
        "made": made,
        "full_house_plus": full_house_plus,
        "has_flush": has_flush,
    }


def _finals_pair_class(
    hole: list[str],
    board: list[str],
    board_counts: dict[str, int],
) -> str:
    hole_ranks = [c[0] for c in hole]
    board_ranks = [c[0] for c in board]
    board_paired = any(count >= 2 for count in board_counts.values())
    board_pair_count = sum(1 for count in board_counts.values() if count >= 2)
    pocket_pair = hole_ranks[0] == hole_ranks[1]
    hole_matches = [rank for rank in hole_ranks if rank in board_counts]

    if pocket_pair:
        pair_idx = _RANK_INDEX.get(hole_ranks[0], -1)
        top_board_idx = max(_RANK_INDEX.get(rank, -1) for rank in board_ranks)
        if board_pair_count >= 2:
            return "pocket_pair_double_paired_board"
        if board_paired:
            return "overpair_board_pair" if pair_idx > top_board_idx else "pocket_pair_board_pair"
        return "overpair" if pair_idx > top_board_idx else "underpair"

    if len(set(hole_matches)) >= 2:
        return "true_two_pair"

    if board_pair_count >= 2:
        return "board_two_pair_only"

    if board_paired and hole_matches:
        pair_rank = max(hole_matches, key=lambda rank: _RANK_INDEX.get(rank, -1))
        top_board = max(board_ranks, key=lambda rank: _RANK_INDEX.get(rank, -1))
        if pair_rank == top_board:
            kicker = _top_pair_kicker_rank(hole_ranks, pair_rank)
            return f"top_pair_{_kicker_bucket(kicker)}_kicker"
        return "board_assisted_two_pair"

    if board_paired:
        return "board_pair_only"

    if hole_matches:
        pair_rank = max(hole_matches, key=lambda rank: _RANK_INDEX.get(rank, -1))
        top_board = max(board_ranks, key=lambda rank: _RANK_INDEX.get(rank, -1))
        if pair_rank == top_board:
            kicker = _top_pair_kicker_rank(hole_ranks, pair_rank)
            return f"top_pair_{_kicker_bucket(kicker)}_kicker"
        board_order = sorted({_RANK_INDEX.get(rank, -1) for rank in board_ranks}, reverse=True)
        pair_idx = _RANK_INDEX.get(pair_rank, -1)
        if len(board_order) > 1 and pair_idx == board_order[1]:
            return "second_pair"
        return "weak_pair"

    return "high_card"


def _top_pair_kicker_rank(hole_ranks: list[str], pair_rank: str) -> int:
    kickers = [
        _RANK_INDEX.get(rank, -1)
        for rank in hole_ranks
        if rank != pair_rank
    ]
    return max(kickers) if kickers else -1


def _kicker_bucket(kicker_idx: int) -> str:
    if kicker_idx >= _RANK_INDEX["Q"]:
        return "strong"
    if kicker_idx >= _RANK_INDEX["T"]:
        return "medium"
    return "weak"


def _has_flush(cards: list[str]) -> bool:
    suits = [c[1] for c in cards if c]
    return any(suits.count(suit) >= 5 for suit in set(suits))


def _has_full_house_plus_from_counts(counts: dict[str, int]) -> bool:
    if any(count >= 4 for count in counts.values()):
        return True
    trips = sum(1 for count in counts.values() if count >= 3)
    pairs = sum(1 for count in counts.values() if count >= 2)
    return trips >= 1 and pairs >= 2


def _has_straight(cards: list[str]) -> bool:
    values = _rank_values(cards)
    return _has_run(values, length=5, span=4)


def _has_four_to_straight(board: list[str]) -> bool:
    values = _rank_values(board)
    return _has_run(values, length=4, span=4)


def _rank_values(cards: list[str]) -> set[int]:
    values = {_RANK_INDEX.get(c[0], -1) for c in cards if c}
    values.discard(-1)
    if _RANK_INDEX["A"] in values:
        values.add(-1)  # wheel ace
    return values


def _has_run(values: set[int], *, length: int, span: int) -> bool:
    ordered = sorted(values)
    for i, start in enumerate(ordered):
        window = [v for v in ordered[i:] if v - start <= span]
        if len(window) >= length:
            return True
    return False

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

    When only the Bayesian profile is available, map profile estimates back to
    the most likely tactical deviations:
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
