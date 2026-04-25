"""Tests for bot2/opponent/patterns.py — pattern detection."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.opponent.stats import SeatCounts
from bot2.opponent.patterns import (
    detect_patterns,
    get_pattern,
    Pattern,
    _PATTERN_MIN_OPPORTUNITIES,
    _PATTERN_CONSISTENCY,
)


def test_empty_counts_no_patterns():
    """Zero data -> no patterns detected."""
    counts = SeatCounts()
    patterns = detect_patterns(counts)
    assert patterns == []
    print("  ok: empty counts -> no patterns")


# --- always_cbets --------------------------------------------------------

def test_always_cbets_detected():
    """Opponent c-bets every flop -> always_cbets pattern."""
    counts = SeatCounts(cbet_opportunities=10, cbets=10)
    patterns = detect_patterns(counts)
    p = get_pattern(patterns, "always_cbets")
    assert p is not None
    assert p.confidence > 0
    print(f"  ok: 10/10 c-bets -> always_cbets (conf={p.confidence:.2f})")


def test_always_cbets_below_threshold_not_detected():
    """Need at least 6 opportunities to fire."""
    counts = SeatCounts(cbet_opportunities=5, cbets=5)
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "always_cbets") is None
    print("  ok: 5 opps insufficient -> not detected")


def test_always_cbets_below_consistency_not_detected():
    """70% c-bet rate isn't quite enough (threshold is 80%)."""
    counts = SeatCounts(cbet_opportunities=10, cbets=7)
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "always_cbets") is None
    print("  ok: 70% c-bet rate -> below threshold")


def test_always_cbets_at_threshold_detected():
    """Exactly 80% over 6 opps fires."""
    counts = SeatCounts(cbet_opportunities=6, cbets=5)  # 83%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "always_cbets") is not None
    print("  ok: 5/6 (83%) at threshold -> detected")


# --- multi_street_barreler ----------------------------------------------

def test_multi_street_barreler_detected():
    """Opponent bets turn often AND river often -> multi_street_barreler."""
    counts = SeatCounts(
        turn_bet_opportunities=8, turn_bets=7,    # 87.5%
        river_bet_opportunities=6, river_bets=5,  # 83%
    )
    patterns = detect_patterns(counts)
    p = get_pattern(patterns, "multi_street_barreler")
    assert p is not None
    print(f"  ok: barrels turn+river -> detected (conf={p.confidence:.2f})")


def test_multi_street_with_low_river_not_detected():
    """High turn-bet but low river-bet -> NOT a multi-street barreler.

    They barrel turn but give up river (less aggressive overall).
    """
    counts = SeatCounts(
        turn_bet_opportunities=8, turn_bets=8,
        river_bet_opportunities=6, river_bets=2,  # 33%
    )
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "multi_street_barreler") is None
    print("  ok: turn-yes river-no -> not detected")


def test_multi_street_no_river_data_still_detected():
    """High turn-bet with insufficient river data -> still fires on turn alone."""
    counts = SeatCounts(
        turn_bet_opportunities=8, turn_bets=7,
        river_bet_opportunities=2, river_bets=2,  # too few river opps
    )
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "multi_street_barreler") is not None
    print("  ok: high turn + insufficient river data -> still detected")


# --- only_premium_3bets ------------------------------------------------

def test_only_premium_3bets_detected():
    """Very rare 3-bets over many hands -> premium-only."""
    counts = SeatCounts(hands_dealt=50, hands_3bet=1)  # 2%
    patterns = detect_patterns(counts)
    p = get_pattern(patterns, "only_premium_3bets")
    assert p is not None
    print(f"  ok: 1/50 (2%) 3-bets -> only_premium_3bets")


def test_only_premium_3bets_needs_30_hands():
    """Below 30 hands of data, this pattern doesn't fire."""
    counts = SeatCounts(hands_dealt=20, hands_3bet=0)
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "only_premium_3bets") is None
    print("  ok: 20 hands insufficient for premium-3bet pattern")


def test_only_premium_3bets_at_4pct_not_detected():
    """At exactly 4% it's borderline — we want strictly below."""
    counts = SeatCounts(hands_dealt=50, hands_3bet=2)  # exactly 4%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "only_premium_3bets") is None
    print("  ok: 4% 3-bet rate -> not detected (gate is strictly below)")


# --- loose_3bettor ------------------------------------------------------

def test_loose_3bettor_detected():
    """Frequent 3-bets over 20+ hands -> loose_3bettor."""
    counts = SeatCounts(hands_dealt=25, hands_3bet=4)  # 16%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "loose_3bettor") is not None
    print(f"  ok: 4/25 (16%) 3-bets -> loose_3bettor")


def test_loose_3bettor_needs_data():
    """Below 20 hands, doesn't fire."""
    counts = SeatCounts(hands_dealt=15, hands_3bet=3)
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "loose_3bettor") is None
    print("  ok: 15 hands -> not enough for loose_3bettor")


# --- calling_station ----------------------------------------------------

def test_calling_station_detected():
    """Opponent folds < 25% to c-bets over 8+ faces -> calling_station."""
    counts = SeatCounts(faced_cbet=10, folded_to_cbet=2)  # 20%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "calling_station") is not None
    print(f"  ok: folds 2/10 (20%) -> calling_station")


def test_calling_station_at_25pct_not_detected():
    """Exactly 25% is the boundary."""
    counts = SeatCounts(faced_cbet=8, folded_to_cbet=2)  # exactly 25%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "calling_station") is None
    print("  ok: 25% fold rate not detected (strictly below)")


# --- folds_to_aggression -----------------------------------------------

def test_folds_to_aggression_detected():
    """Opponent folds 65%+ to c-bets over 6+ faces -> folds_to_aggression."""
    counts = SeatCounts(faced_cbet=8, folded_to_cbet=6)  # 75%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "folds_to_aggression") is not None
    print(f"  ok: folds 6/8 (75%) -> folds_to_aggression")


def test_folds_to_aggression_at_60pct_not_detected():
    """60% isn't enough, threshold is 65%."""
    counts = SeatCounts(faced_cbet=10, folded_to_cbet=6)  # 60%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "folds_to_aggression") is None
    print("  ok: 60% fold rate -> below threshold")


# --- passive_postflop --------------------------------------------------

def test_passive_postflop_detected():
    """Aggression below 25% over 15+ postflop actions -> passive_postflop."""
    counts = SeatCounts(postflop_actions=20, postflop_aggressive=3)  # 15%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "passive_postflop") is not None
    print(f"  ok: 3/20 (15%) aggressive -> passive_postflop")


def test_aggressive_postflop_not_detected():
    """High aggression -> no passive pattern."""
    counts = SeatCounts(postflop_actions=20, postflop_aggressive=12)  # 60%
    patterns = detect_patterns(counts)
    assert get_pattern(patterns, "passive_postflop") is None
    print("  ok: 60% aggression -> no passive pattern")


# --- multiple patterns ------------------------------------------------

def test_aggressor_archetype_multiple_patterns():
    """A maniac-like opponent triggers multiple patterns."""
    counts = SeatCounts(
        hands_dealt=50, hands_voluntary=40, hands_pfr=35, hands_3bet=10,
        cbet_opportunities=15, cbets=14,
        turn_bet_opportunities=10, turn_bets=9,
        river_bet_opportunities=6, river_bets=5,
        faced_cbet=10, folded_to_cbet=2,
        postflop_actions=30, postflop_aggressive=20,
    )
    patterns = detect_patterns(counts)
    names = {p.name for p in patterns}
    assert "always_cbets" in names
    assert "multi_street_barreler" in names
    assert "loose_3bettor" in names
    print(f"  ok: maniac-like -> {names}")


def test_nit_archetype():
    """A nit triggers premium_3bet + passive_postflop."""
    counts = SeatCounts(
        hands_dealt=60, hands_voluntary=10, hands_pfr=8, hands_3bet=1,  # 1.7%
        cbet_opportunities=8, cbets=4,                  # 50%
        turn_bet_opportunities=5, turn_bets=2,          # 40%
        faced_cbet=6, folded_to_cbet=4,                 # 67%
        postflop_actions=20, postflop_aggressive=4,     # 20%
    )
    patterns = detect_patterns(counts)
    names = {p.name for p in patterns}
    assert "only_premium_3bets" in names
    assert "passive_postflop" in names
    assert "folds_to_aggression" in names
    print(f"  ok: nit-like -> {names}")


# --- helpers ----------------------------------------------------------

def test_get_pattern_helper():
    counts = SeatCounts(cbet_opportunities=10, cbets=10)
    patterns = detect_patterns(counts)
    p = get_pattern(patterns, "always_cbets")
    assert p is not None
    assert p.name == "always_cbets"
    assert get_pattern(patterns, "nonexistent") is None
    print("  ok: get_pattern helper works")


def test_pattern_confidence_in_range():
    """Confidence is always 0-1."""
    test_cases = [
        SeatCounts(cbet_opportunities=10, cbets=10),
        SeatCounts(cbet_opportunities=100, cbets=100),
        SeatCounts(turn_bet_opportunities=20, turn_bets=20,
                   river_bet_opportunities=20, river_bets=20),
    ]
    for counts in test_cases:
        for p in detect_patterns(counts):
            assert 0.0 <= p.confidence <= 1.0, \
                f"{p.name} has confidence {p.confidence}"
    print("  ok: confidences always in [0, 1]")


def main() -> int:
    tests = [
        test_empty_counts_no_patterns,
        test_always_cbets_detected,
        test_always_cbets_below_threshold_not_detected,
        test_always_cbets_below_consistency_not_detected,
        test_always_cbets_at_threshold_detected,
        test_multi_street_barreler_detected,
        test_multi_street_with_low_river_not_detected,
        test_multi_street_no_river_data_still_detected,
        test_only_premium_3bets_detected,
        test_only_premium_3bets_needs_30_hands,
        test_only_premium_3bets_at_4pct_not_detected,
        test_loose_3bettor_detected,
        test_loose_3bettor_needs_data,
        test_calling_station_detected,
        test_calling_station_at_25pct_not_detected,
        test_folds_to_aggression_detected,
        test_folds_to_aggression_at_60pct_not_detected,
        test_passive_postflop_detected,
        test_aggressive_postflop_not_detected,
        test_aggressor_archetype_multiple_patterns,
        test_nit_archetype,
        test_get_pattern_helper,
        test_pattern_confidence_in_range,
    ]
    print("[bot2 patterns tests]")
    failed = 0
    for t in tests:
        try:
            t()
        except AssertionError as e:
            print(f"  FAIL: {t.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR: {t.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print()
    if failed:
        print(f"{failed} TEST(S) FAILED")
        return 1
    print(f"ALL {len(tests)} TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())