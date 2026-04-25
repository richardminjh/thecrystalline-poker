"""Range inference: given opponent profile + action sequence, estimate range.

Replaces the position-based default in bot2/postflop.py:_estimate_villain_range
when we have reliable opponent data.

Inputs:
  - opp_profile: OpponentProfile (with stats + reliability flags)
  - action_kind: 'open' | '3bet' | '4bet'
  - opener_position: opponent's position (for fallback range)

Outputs:
  - Range: dict[hand_key, weight]

Strategy:
  - Start with the position-based default range
  - If profile reliable AND profile differs significantly from prior -> shift
  - Wider than expected: add weaker hands at fractional weight
  - Tighter than expected: drop bluffs and weaker pairs
  - Always preserve premium core (AA/KK/AKs/etc.)
"""
from __future__ import annotations

from ..ranges import (
    Range,
    assume_villain_open_range,
    assume_villain_3bet_range,
    assume_villain_4bet_range,
)
from .profile import OpponentProfile


# Frequencies above/below these gates trigger range shifts.
# Numbers are based on Bayesian posterior estimates, not raw counts.
_OPEN_TIGHT_GATE = 0.18         # below this VPIP, opponent is tight
_OPEN_LOOSE_GATE = 0.35         # above this, opponent is loose
_3BET_TIGHT_GATE = 0.045        # below this 3bet%, opponent's 3bet is just nuts
_3BET_LOOSE_GATE = 0.10         # above this, opponent 3bets light

# Hand classes that get added when opponent is loose (in priority order)
# Hands that are NOT in standard BTN open range (so they actually expand it)
# These are trash hands only a maniac/loose-aggressive opponent opens.
_LOOSE_OPEN_ADDITIONS = [
    # Offsuit junk that only loose players open
    "98o", "87o", "76o", "65o", "54o",
    "K8o", "K7o", "K6o",
    "Q8o", "Q7o", "J8o", "J7o", "T8o", "T7o",
    "97o", "86o", "75o", "64o",
    "A6o", "A5o", "A4o", "A3o", "A2o",
    "K5o", "K4o", "K3o", "K2o",
    "Q6o", "Q5o", "Q4o", "Q3o", "Q2o",
    # Suited junk gappers that aren't in BTN open
    "63s", "52s", "42s", "32s",
    "94s", "84s", "74s",
    "73s", "62s",
]

_LOOSE_3BET_ADDITIONS = [
    "TT", "99", "88",          # mid-pair value
    "AJs", "KQs",              # broadway value
    "A4s", "A3s", "A2s",       # low suited aces (blocker bluffs)
    "65s", "54s", "T9s",       # connectors
    "AQo", "KQo",              # offsuit broadways
]

# Hand classes to remove when opponent is tight (in priority order — strip
# weakest first)
_TIGHT_3BET_REMOVALS = [
    "76s", "65s", "54s",       # bluffs first
    "A5s", "A4s", "A3s", "A2s",
    "AQs", "AJs",              # then weaker value
]

_TIGHT_OPEN_REMOVALS = [
    "K2s", "53s", "T9o", "Q4s", "J6s", "T6s",
    "A2o", "A3o", "A4o", "K9o", "Q9o", "J9o",
    "K8s", "K7s", "K6s", "K5s",
    "Q8s", "Q7s", "Q6s",
    "J8s", "J7s", "T7s", "97s", "86s",
    "75s", "64s", "54s",
    "A9o", "A8o", "A7o", "KTo", "QTo", "JTo",
    "T9o",
]


def _add_hands(r: Range, hands: list[str], weight: float = 0.5) -> Range:
    """Add hands to a range (don't override existing weights)."""
    out = dict(r)
    for h in hands:
        if h not in out:
            out[h] = weight
    return out


def _remove_hands(r: Range, hands: list[str]) -> Range:
    """Remove specific hands from a range."""
    return {k: v for k, v in r.items() if k not in hands}


def infer_open_range(
    opp_profile: OpponentProfile | None,
    opener_position: str,
) -> Range:
    """Estimate opener's range based on profile + position.

    Falls back to position-based default when profile is unreliable.
    """
    base = assume_villain_open_range(opener_position)

    if opp_profile is None or not opp_profile.vpip_reliable:
        return base

    vpip = opp_profile.vpip

    if vpip >= _OPEN_LOOSE_GATE:
        # Opponent opens wider than typical — add speculative hands
        # The further above the gate, the more we add
        excess = (vpip - _OPEN_LOOSE_GATE) / (1.0 - _OPEN_LOOSE_GATE)
        # Add up to ~20 hands at weight scaled by how loose they are
        n_to_add = min(int(excess * 30) + 5, len(_LOOSE_OPEN_ADDITIONS))
        weight = min(0.3 + excess * 0.5, 0.8)
        return _add_hands(base, _LOOSE_OPEN_ADDITIONS[:n_to_add], weight=weight)

    if vpip <= _OPEN_TIGHT_GATE:
        # Opponent opens much tighter than typical — strip weaker hands
        deficit = (_OPEN_TIGHT_GATE - vpip) / _OPEN_TIGHT_GATE
        n_to_remove = min(int(deficit * 25) + 3, len(_TIGHT_OPEN_REMOVALS))
        return _remove_hands(base, _TIGHT_OPEN_REMOVALS[:n_to_remove])

    return base


def infer_3bet_range(
    opp_profile: OpponentProfile | None,
    three_bettor_position: str,
) -> Range:
    """Estimate 3-bettor's range based on their 3-bet frequency.

    Tight 3-betters: just premium value. Loose 3-betters: include light bluffs.
    """
    base = assume_villain_3bet_range(three_bettor_position)

    if opp_profile is None or not opp_profile.three_bet_reliable:
        return base

    three_bet_freq = opp_profile.three_bet

    if three_bet_freq >= _3BET_LOOSE_GATE:
        # Opponent 3-bets a wide range — add value + bluffs
        excess = (three_bet_freq - _3BET_LOOSE_GATE) / 0.10
        n_to_add = min(int(excess * 8) + 3, len(_LOOSE_3BET_ADDITIONS))
        weight = min(0.4 + excess * 0.4, 0.9)
        return _add_hands(base, _LOOSE_3BET_ADDITIONS[:n_to_add], weight=weight)

    if three_bet_freq <= _3BET_TIGHT_GATE:
        # Opponent only 3-bets the nuts — strip bluffs and weaker value
        n_to_remove = len(_TIGHT_3BET_REMOVALS)
        return _remove_hands(base, _TIGHT_3BET_REMOVALS[:n_to_remove])

    return base


def infer_4bet_range(
    opp_profile: OpponentProfile | None,
) -> Range:
    """Estimate 4-bettor's range. Almost always nuts; profile rarely shifts this.

    The 4-bet sample size is so small in 200-hand matches that we essentially
    always use the default tight range.
    """
    return assume_villain_4bet_range()


def infer_villain_range_from_action(
    opp_profile: OpponentProfile | None,
    n_preflop_raises: int,
    villain_position: str,
) -> Range:
    """Top-level helper: pick the right range function based on action count.

    n_preflop_raises:
      0 -> villain limped or hasn't acted (use open range as default)
      1 -> villain opened (use open range)
      2 -> villain 3-bet (use 3bet range)
      3+ -> villain 4-bet+ (use 4bet range)
    """
    if n_preflop_raises >= 3:
        return infer_4bet_range(opp_profile)
    if n_preflop_raises == 2:
        return infer_3bet_range(opp_profile, villain_position)
    return infer_open_range(opp_profile, villain_position)