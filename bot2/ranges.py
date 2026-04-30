"""Preflop range tables for 6-max NLHE.

Encoded as Range = dict[hand_key, weight] (Option A from design discussion).
Hand keys are the 169-bucket form: "AA", "AKs", "AKo", "72o", etc.
Weights are 0.0 to 1.0.

Ranges follow published 6-max GTO charts (RangeConverter / GTO Wizard
shape) with two adjustments:
- Slightly conservative on the edges (we'd rather fold 76s in EP than open
  it; the EV difference is tiny and we play postflop better with our
  tighter range)
- Frequency-mixed for hands at the boundary (50/50 raise-or-fold for
  marginal hands)

Stack depth modifies ranges: short stacks tighten, very short stacks shift
to push-fold.
"""
from __future__ import annotations

from typing import Iterable

# Type alias for clarity
Range = dict[str, float]


# ----------------------------------------------------------------------------
# Hand key utilities
# ----------------------------------------------------------------------------

_RANK_ORDER = "23456789TJQKA"
_RANK_INDEX = {r: i for i, r in enumerate(_RANK_ORDER)}


def hand_key(hole: list[str]) -> str:
    """Convert two cards (e.g. ['As', 'Kh']) to canonical 169-bucket key.

    Returns one of: 'AA' (pair), 'AKs' (suited), 'AKo' (offsuit).
    Higher rank always first.
    """
    if len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANK_INDEX[r1] < _RANK_INDEX[r2]:
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


def all_hand_keys() -> list[str]:
    """Return all 169 canonical hand keys."""
    keys = []
    for i, r1 in enumerate(_RANK_ORDER):
        for j, r2 in enumerate(_RANK_ORDER):
            if i < j:
                keys.append(r2 + r1 + "s")  # suited
                keys.append(r2 + r1 + "o")  # offsuit
            elif i == j:
                keys.append(r1 + r2)  # pair
    return keys


def _flat(keys: Iterable[str], weight: float = 1.0) -> Range:
    """Build a range from a flat iterable of keys, all at the same weight.

    Sorts keys to guarantee deterministic dict ordering regardless of
    whether input is a set, frozenset, or list. This prevents
    PYTHONHASHSEED from affecting our sampling order downstream
    (random.choices over a dict's items is order-sensitive).
    """
    return {k: weight for k in sorted(keys)}


def _merge(*ranges: Range) -> Range:
    """Merge multiple ranges. Later ranges override earlier on conflict."""
    out: Range = {}
    for r in ranges:
        out.update(r)
    return out


def normalize(r: Range) -> Range:
    """Drop zero-weight entries; clamp weights to [0, 1]."""
    return {k: max(0.0, min(1.0, w)) for k, w in r.items() if w > 0}


# ----------------------------------------------------------------------------
# Stack depth classification
# ----------------------------------------------------------------------------

def stack_depth_class(eff_stack_bb: float) -> str:
    """Return 'critical' | 'short' | 'medium' | 'deep'."""
    if eff_stack_bb < 10:
        return "critical"
    if eff_stack_bb < 20:
        return "short"
    if eff_stack_bb < 50:
        return "medium"
    return "deep"


# ----------------------------------------------------------------------------
# Open-raise ranges by position
# ----------------------------------------------------------------------------
# Source: 6-max 100bb published GTO ranges, slightly tightened on the edge.
# ~14% from UTG, ~22% from CO, ~40% from BTN, ~50% from SB.

_OPEN_UTG = _flat({
    # All pairs 77+
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77",
    # Suited broadways and aces
    "AKs", "AQs", "AJs", "ATs", "KQs", "KJs", "QJs",
    # Offsuit broadway
    "AKo", "AQo",
})

_OPEN_MP = _merge(_OPEN_UTG, _flat({
    "66", "55",
    "A9s", "A8s", "A7s", "A5s",
    "KTs", "K9s", "QTs", "JTs", "T9s",
    "AJo", "KQo",
}))

_OPEN_CO = _merge(_OPEN_MP, _flat({
    "44", "33", "22",
    "A6s", "A4s", "A3s", "A2s",
    "K8s", "K7s", "Q9s", "J9s", "T8s", "98s", "87s", "76s", "65s",
    "ATo", "KJo", "QJo",
}))

_OPEN_BTN = _merge(_OPEN_CO, _flat({
    "K6s", "K5s", "K4s", "K3s", "K2s",
    "Q8s", "Q7s", "Q6s", "Q5s",
    "J8s", "J7s", "T7s", "97s", "86s", "75s", "64s", "54s",
    "A9o", "A8o", "A7o", "KTo", "QTo", "JTo", "T9o",
}))

# SB has no callers behind, so opens wider than UTG but with more bias
# toward 3-betting rather than flatting (you don't want to flat OOP). The
# range is structured as raise-or-fold here.
_OPEN_SB = _merge(_OPEN_BTN, _flat({
    "Q4s", "Q3s", "Q2s", "J6s", "J5s", "J4s", "J3s", "J2s",
    "T6s", "T5s", "96s", "85s", "53s", "43s",
    "A6o", "A5o", "A4o", "A3o", "A2o", "K9o", "Q9o", "J9o",
}))

# Frequency-mixed hands (encoded explicitly at 0.5)
_OPEN_BTN_MIX = _flat({"K2s", "53s", "T9o"}, weight=0.5)
_OPEN_BTN = _merge(_OPEN_BTN, _OPEN_BTN_MIX)


def open_range(position: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we open-raise from this position at this stack depth."""
    depth = stack_depth_class(eff_stack_bb)

    if depth == "critical" or eff_stack_bb <= 15:
        # Short stacks: collapse to push-fold, this fn returns the shoving range
        return shoving_range(eff_stack_bb, position)

    base = {
        "UTG": _OPEN_UTG,
        "MP": _OPEN_MP,
        "CO": _OPEN_CO,
        "BTN": _OPEN_BTN,
        "SB": _OPEN_SB,
        # BB never opens (everyone before has folded means hand is over)
        "BB": _flat([]),
    }.get(position, _OPEN_BTN)

    if depth == "medium":
        # Tighten: drop the speculative bottom of the BTN/SB ranges
        speculative = {"K2s", "Q2s", "J2s", "53s", "43s", "85s", "96s",
                       "A2o", "A3o", "A4o", "K9o", "Q9o", "J9o"}
        base = {k: w for k, w in base.items() if k not in speculative}

    return base


# ----------------------------------------------------------------------------
# Call vs open ranges
# ----------------------------------------------------------------------------
# Hands that flat an open from a given opener position. These tend to be:
# - Pocket pairs (set-mining)
# - Suited connectors and gappers (postflop playability)
# - Suited broadways too weak to 3-bet but too strong to fold

_CALL_VS_UTG_OPEN = _flat({
    "TT", "99", "88", "77", "66", "55",
    "AQs", "AJs", "ATs", "KQs", "KJs", "QJs", "JTs", "T9s",
    "AQo", "KQo",
})

_CALL_VS_MP_OPEN = _merge(_CALL_VS_UTG_OPEN, _flat({
    "44", "33", "22",
    "KTs", "QTs", "T8s", "98s", "87s",
    "AJo", "KJo",
}))

_CALL_VS_CO_OPEN = _merge(_CALL_VS_MP_OPEN, _flat({
    "A9s", "A8s", "A7s", "A5s", "A4s",
    "K9s", "Q9s", "J9s", "76s", "65s",
    "ATo", "QJo",
}))

_CALL_VS_BTN_OPEN = _merge(_CALL_VS_CO_OPEN, _flat({
    "A6s", "A3s", "A2s",
    "K8s", "Q8s", "J8s", "T7s", "97s", "86s", "75s", "54s",
    "JTo", "T9o",
}))


def call_open_range(my_pos: str, opener_pos: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we flat vs an open from opener_pos."""
    depth = stack_depth_class(eff_stack_bb)

    if depth in ("critical", "short"):
        # Short stacks should not flat — call only with premium hands
        return _flat({"AA", "KK", "QQ", "AKs", "AKo"}, weight=0.5)

    base = {
        "UTG": _CALL_VS_UTG_OPEN,
        "MP": _CALL_VS_MP_OPEN,
        "CO": _CALL_VS_CO_OPEN,
        "BTN": _CALL_VS_BTN_OPEN,
        "SB": _CALL_VS_BTN_OPEN,  # SB flats wider but OOP — we use BTN range
    }.get(opener_pos, _CALL_VS_BTN_OPEN)

    # BB defends wider than other positions because of pot odds (already
    # invested 1 BB). We add some speculative hands.
    if my_pos == "BB":
        bb_extra = _flat({
            "K7s", "K6s", "K5s", "K4s", "K3s", "K2s",
            "Q7s", "Q6s", "Q5s", "J7s", "T6s", "96s", "85s", "64s", "53s",
            "A9o", "A8o", "KTo", "QTo",
        }, weight=0.6)
        base = _merge(base, bb_extra)

    if depth == "medium":
        # Drop bottom of range
        base = {k: w for k, w in base.items() if w >= 0.5 and not k.endswith("o") or k in (
            "AKo", "AQo", "AJo", "KQo", "KJo", "QJo", "JTo", "ATo"
        )}

    return base


# ----------------------------------------------------------------------------
# 3-bet ranges
# ----------------------------------------------------------------------------
# 3-bet ranges are polarized: value (premium hands) + bluff (suited aces,
# suited connectors that block opener's range and have postflop equity).

_THREE_BET_VALUE = _flat({"AA", "KK", "QQ", "JJ", "AKs", "AKo", "AQs"})

_THREE_BET_BLUFF = _flat({
    "A5s", "A4s", "A3s", "A2s",  # blocker bluffs
    "76s", "65s", "54s",          # equity bluffs
}, weight=1.0)

_THREE_BET_BTN_VS_CO = _merge(_THREE_BET_VALUE, _THREE_BET_BLUFF)
_THREE_BET_BTN_VS_MP = _flat({"AA", "KK", "QQ", "AKs", "AKo", "A5s"})
_THREE_BET_BTN_VS_UTG = _flat({"AA", "KK", "QQ", "AKs", "AKo"})


def three_bet_range(my_pos: str, opener_pos: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we 3-bet vs an open from opener_pos."""
    depth = stack_depth_class(eff_stack_bb)

    if depth in ("critical", "short"):
        # Short stacks: 3-bet means commit. Nuts only.
        return _flat({"AA", "KK", "QQ", "AKs", "AKo"})

    # Position-dependent 3-bet width
    if opener_pos == "UTG":
        return _THREE_BET_BTN_VS_UTG
    if opener_pos == "MP":
        return _THREE_BET_BTN_VS_MP
    # CO/BTN/SB opens — wider 3-bet range
    return _THREE_BET_BTN_VS_CO


# ----------------------------------------------------------------------------
# Call vs 3-bet ranges
# ----------------------------------------------------------------------------
# When facing a 3-bet, our calling range is much narrower than our flat-vs-open
# range. We need to set-mine or have postflop strength.

_CALL_VS_3BET = _flat({
    "JJ", "TT", "99", "88",  # set-mining pairs
    "AQs", "AJs", "KQs",      # suited broadways
})


def call_3bet_range(my_pos: str, three_bettor_pos: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we call a 3-bet with."""
    depth = stack_depth_class(eff_stack_bb)

    if depth in ("critical", "short"):
        # Short: don't call 3-bets, only 4-bet shove or fold
        return _flat([])

    return _CALL_VS_3BET


# ----------------------------------------------------------------------------
# 4-bet ranges
# ----------------------------------------------------------------------------
# Very tight value, occasional bluff with blockers.

_FOUR_BET_VALUE = _flat({"AA", "KK", "AKs"})
_FOUR_BET_BLUFF = _flat({"A5s"}, weight=0.3)


def four_bet_range(my_pos: str, three_bettor_pos: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we 4-bet vs a 3-bet."""
    depth = stack_depth_class(eff_stack_bb)

    if depth in ("critical", "short"):
        return _flat({"AA", "KK", "QQ", "AKs", "AKo"})

    return _merge(_FOUR_BET_VALUE, _FOUR_BET_BLUFF)


# ----------------------------------------------------------------------------
# Call vs 4-bet ranges
# ----------------------------------------------------------------------------
# Premium-only at this point. Most 4-bet pots stack off if hands continue.

def call_4bet_range(my_pos: str, four_bettor_pos: str, eff_stack_bb: float = 100.0) -> Range:
    """Hands we call a 4-bet with. Almost nothing — most 4-bets stack off."""
    return _flat({"QQ", "AKs", "AKo"})


# ----------------------------------------------------------------------------
# Push-fold (shoving) ranges for short stacks
# ----------------------------------------------------------------------------
# Based on Nash equilibrium push-fold charts for tournament play.
# Wider with shorter stacks; tighter from earlier positions.

_PUSH_5BB_BTN = _flat({
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66", "55", "44", "33", "22",
    "AKs", "AKo", "AQs", "AQo", "AJs", "AJo", "ATs", "ATo",
    "A9s", "A9o", "A8s", "A8o", "A7s", "A7o", "A6s", "A5s", "A4s", "A3s", "A2s",
    "KQs", "KQo", "KJs", "KJo", "KTs", "KTo", "K9s", "K8s",
    "QJs", "QJo", "QTs", "JTs", "T9s",
})

_PUSH_10BB_BTN = _flat({
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66", "55",
    "AKs", "AKo", "AQs", "AQo", "AJs", "AJo", "ATs", "A9s", "A8s", "A7s", "A5s",
    "KQs", "KQo", "KJs", "KTs", "QJs",
})

_PUSH_15BB_UTG = _flat({
    "AA", "KK", "QQ", "JJ", "TT", "99",
    "AKs", "AKo", "AQs", "AJs",
})


def shoving_range(eff_stack_bb: float, position: str) -> Range:
    """Push-fold range for short stacks.

    Tighter from earlier positions. We approximate Nash push-fold:
    - <= 5 BB: very wide from BTN/SB, still tight from EP
    - <= 10 BB: standard push-fold
    - <= 15 BB: tight push-fold from UTG, wider from BTN
    """
    if eff_stack_bb <= 5:
        if position in ("BTN", "SB", "CO"):
            return _PUSH_5BB_BTN
        return _PUSH_10BB_BTN  # tighter from EP even at 5bb
    if eff_stack_bb <= 10:
        if position in ("BTN", "SB", "CO"):
            return _PUSH_10BB_BTN
        return _PUSH_15BB_UTG
    if eff_stack_bb <= 15:
        if position in ("BTN", "SB"):
            return _PUSH_10BB_BTN
        return _PUSH_15BB_UTG
    # Above 15bb, no shoving range — use standard open ranges
    return open_range(position, eff_stack_bb)


# ----------------------------------------------------------------------------
# Villain range estimation (used in equity calculations)
# ----------------------------------------------------------------------------

def assume_villain_open_range(opener_pos: str) -> Range:
    """When we don't know anything about an opener, assume they have the
    standard open range from their position."""
    return open_range(opener_pos, eff_stack_bb=100.0)


def assume_villain_3bet_range(three_bettor_pos: str) -> Range:
    """When facing a 3-bet, this is the opponent's likely holding."""
    return _merge(_THREE_BET_VALUE, _THREE_BET_BLUFF)


def assume_villain_4bet_range() -> Range:
    """When facing a 4-bet, the range is tight."""
    return _flat({"AA", "KK", "QQ", "AKs", "AKo"})
