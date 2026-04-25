"""Pattern detection from opponent stats.

Patterns are concrete behavioral signatures, not just "loose" or "tight"
labels. Each pattern requires (a) sufficient sample size, and (b)
consistency above a threshold.

Inputs: SeatCounts (raw counts).
Outputs: list of Pattern objects with metadata.

Patterns are consumed by exploit.py to suggest specific deviations.
"""
from __future__ import annotations

from dataclasses import dataclass

from .stats import SeatCounts


# ---- Firing thresholds (opportunity count + consistency rate) -----------
# Lower than the profile-reliability threshold (15) because patterns are
# more permissive — we just need to spot a tendency.

_PATTERN_MIN_OPPORTUNITIES = 6
_PATTERN_CONSISTENCY = 0.80  # 80% consistency required

# For tight patterns (e.g. "rarely 3-bets"), we need a different reading:
# absolute frequency below threshold over sufficient hands_dealt.
_TIGHT_3BET_HANDS_THRESHOLD = 30
_TIGHT_3BET_FREQUENCY_GATE = 0.04  # 3-bets below 4% over 30+ hands


@dataclass
class Pattern:
    """A detected behavioral pattern.

    name: short identifier ("always_cbets", "only_premium_3bets", etc.)
    confidence: 0.0-1.0, based on sample size and rate
    sample_size: number of relevant observations
    description: human-readable
    """
    name: str
    confidence: float
    sample_size: int
    description: str


def detect_patterns(counts: SeatCounts) -> list[Pattern]:
    """Run all detectors and return matched patterns."""
    patterns: list[Pattern] = []

    p = _detect_always_cbets(counts)
    if p:
        patterns.append(p)

    p = _detect_multi_street_barreler(counts)
    if p:
        patterns.append(p)

    p = _detect_only_premium_3bets(counts)
    if p:
        patterns.append(p)

    p = _detect_loose_3bettor(counts)
    if p:
        patterns.append(p)

    p = _detect_calling_station(counts)
    if p:
        patterns.append(p)

    p = _detect_passive_postflop(counts)
    if p:
        patterns.append(p)

    p = _detect_folds_to_aggression(counts)
    if p:
        patterns.append(p)

    return patterns


# ---- Individual detectors ------------------------------------------------

def _detect_always_cbets(counts: SeatCounts) -> Pattern | None:
    """Opponent c-bets the flop almost always (>= 80%, >= 6 opportunities).

    Exploit: their c-bet range is uncapped — full range, not strong hands.
    Don't fold marginal hands to their c-bet; can floats and steal.
    """
    if counts.cbet_opportunities < _PATTERN_MIN_OPPORTUNITIES:
        return None
    rate = counts.cbets / counts.cbet_opportunities
    if rate < _PATTERN_CONSISTENCY:
        return None
    confidence = min(rate, counts.cbet_opportunities / 20.0)
    return Pattern(
        name="always_cbets",
        confidence=confidence,
        sample_size=counts.cbet_opportunities,
        description=f"C-bets {rate:.0%} of flops over {counts.cbet_opportunities} opportunities",
    )


def _detect_multi_street_barreler(counts: SeatCounts) -> Pattern | None:
    """Opponent bets turn AND river at high frequency.

    This is the Aggressor archetype — barrels relentlessly. The exploit:
    they don't have value on most barrels, so we should call lighter or
    raise back to fold them out — but practically, we just need to fold
    marginal made hands earlier vs them.
    """
    if counts.turn_bet_opportunities < _PATTERN_MIN_OPPORTUNITIES:
        return None
    turn_rate = counts.turn_bets / counts.turn_bet_opportunities

    # River sample may be smaller; weight optionally
    river_rate = (
        counts.river_bets / counts.river_bet_opportunities
        if counts.river_bet_opportunities >= 3
        else None
    )

    # Turn-barrel fires if turn rate >= threshold
    if turn_rate < _PATTERN_CONSISTENCY:
        return None

    # If we also have river data and it's low, downgrade — they barrel turn
    # but check rivers (less aggressive overall)
    if river_rate is not None and river_rate < 0.5:
        return None

    confidence = min(turn_rate, counts.turn_bet_opportunities / 15.0)
    desc = f"Turn-bets {turn_rate:.0%} ({counts.turn_bet_opportunities} opps)"
    if river_rate is not None:
        desc += f", River-bets {river_rate:.0%} ({counts.river_bet_opportunities} opps)"
    return Pattern(
        name="multi_street_barreler",
        confidence=confidence,
        sample_size=counts.turn_bet_opportunities,
        description=desc,
    )


def _detect_only_premium_3bets(counts: SeatCounts) -> Pattern | None:
    """Opponent only 3-bets premium hands.

    Detected when: 3-bet frequency is very low over 30+ hands. The exploit:
    when they 3-bet, fold everything except AA/KK/AKs.
    """
    if counts.hands_dealt < _TIGHT_3BET_HANDS_THRESHOLD:
        return None
    rate = counts.hands_3bet / counts.hands_dealt
    if rate >= _TIGHT_3BET_FREQUENCY_GATE:
        return None
    # Also need to have actually seen at least one 3-bet (or zero, which is
    # itself diagnostic)
    confidence = min(1.0, counts.hands_dealt / 50.0)
    return Pattern(
        name="only_premium_3bets",
        confidence=confidence,
        sample_size=counts.hands_dealt,
        description=f"3-bets only {rate:.1%} over {counts.hands_dealt} hands (premium-only)",
    )


def _detect_loose_3bettor(counts: SeatCounts) -> Pattern | None:
    """Opponent 3-bets too often (>= 12% over 20+ hands).

    Exploit: their 3-bet range includes bluffs. We can call wider, even
    4-bet light at times.
    """
    if counts.hands_dealt < 20:
        return None
    rate = counts.hands_3bet / counts.hands_dealt
    if rate < 0.12:
        return None
    confidence = min(1.0, counts.hands_dealt / 50.0)
    return Pattern(
        name="loose_3bettor",
        confidence=confidence,
        sample_size=counts.hands_dealt,
        description=f"3-bets {rate:.1%} of hands ({counts.hands_dealt} obs)",
    )


def _detect_calling_station(counts: SeatCounts) -> Pattern | None:
    """Opponent rarely folds to c-bets (folds < 25% over 8+ faces).

    Exploit: don't bluff them. Value-bet thinner.
    """
    if counts.faced_cbet < 8:
        return None
    fold_rate = counts.folded_to_cbet / counts.faced_cbet
    if fold_rate >= 0.25:
        return None
    confidence = min(1.0, counts.faced_cbet / 20.0)
    return Pattern(
        name="calling_station",
        confidence=confidence,
        sample_size=counts.faced_cbet,
        description=f"Folds {fold_rate:.0%} to c-bets ({counts.faced_cbet} faces)",
    )


def _detect_folds_to_aggression(counts: SeatCounts) -> Pattern | None:
    """Opponent folds to c-bets at very high rate (>= 65% over 6+ faces).

    Exploit: bluff them more often, particularly on dry boards as the
    preflop aggressor.
    """
    if counts.faced_cbet < _PATTERN_MIN_OPPORTUNITIES:
        return None
    fold_rate = counts.folded_to_cbet / counts.faced_cbet
    if fold_rate < 0.65:
        return None
    confidence = min(1.0, counts.faced_cbet / 15.0)
    return Pattern(
        name="folds_to_aggression",
        confidence=confidence,
        sample_size=counts.faced_cbet,
        description=f"Folds {fold_rate:.0%} to c-bets ({counts.faced_cbet} faces)",
    )


def _detect_passive_postflop(counts: SeatCounts) -> Pattern | None:
    """Opponent rarely bets/raises postflop (aggression < 25% over 15+ actions).

    Exploit: when they DO bet, they have a hand. Fold marginal hands to
    their bets; their 'check' lines are weakness.
    """
    if counts.postflop_actions < 15:
        return None
    af = counts.postflop_aggressive / counts.postflop_actions
    if af >= 0.25:
        return None
    confidence = min(1.0, counts.postflop_actions / 30.0)
    return Pattern(
        name="passive_postflop",
        confidence=confidence,
        sample_size=counts.postflop_actions,
        description=f"Aggression {af:.0%} ({counts.postflop_actions} actions)",
    )


# ---- Lookup helper -------------------------------------------------------

def get_pattern(patterns: list[Pattern], name: str) -> Pattern | None:
    """Find a named pattern in the list, or None."""
    for p in patterns:
        if p.name == name:
            return p
    return None