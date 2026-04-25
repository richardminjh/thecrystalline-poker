"""Tests for bot2/opponent/range_inference.py."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.opponent.profile import OpponentProfile
from bot2.opponent.stats import SeatCounts
from bot2.opponent.range_inference import (
    infer_open_range,
    infer_3bet_range,
    infer_4bet_range,
    infer_villain_range_from_action,
)
from bot2.ranges import assume_villain_open_range, assume_villain_3bet_range


def _profile(
    *,
    hands_dealt=50,
    vpip=0.25,
    pfr=0.18,
    three_bet=0.06,
    cbet=0.65,
    fold_to_cbet=0.45,
    aggression_factor=0.40,
    fold_to_three_bet=0.55,
):
    """Construct a reliable profile with custom frequencies (for tests)."""
    return OpponentProfile(
        seat=2,
        hands_dealt=hands_dealt,
        vpip=vpip, pfr=pfr, three_bet=three_bet,
        fold_to_three_bet=fold_to_three_bet,
        cbet=cbet, fold_to_cbet=fold_to_cbet,
        aggression_factor=aggression_factor,
        vpip_reliable=hands_dealt >= 15,
        pfr_reliable=hands_dealt >= 15,
        three_bet_reliable=hands_dealt >= 15,
        fold_to_three_bet_reliable=hands_dealt >= 15,
        cbet_reliable=hands_dealt >= 15,
        fold_to_cbet_reliable=hands_dealt >= 15,
        aggression_reliable=hands_dealt >= 15,
    )


# --- open range inference -----------------------------------------------

def test_no_profile_uses_default():
    """No profile -> default open range."""
    r = infer_open_range(None, "BTN")
    expected = assume_villain_open_range("BTN")
    assert r == expected
    print("  ok: no profile -> default open range")


def test_unreliable_profile_uses_default():
    """Unreliable profile -> default open range (same as no profile)."""
    p = _profile(hands_dealt=5, vpip=0.50)  # very loose, but unreliable
    r = infer_open_range(p, "BTN")
    expected = assume_villain_open_range("BTN")
    assert r == expected, "unreliable should fall back to default"
    print("  ok: unreliable profile -> default")


def test_loose_opponent_widens_range():
    """High-VPIP opponent gets a wider open range estimate.

    We test from UTG (narrow base range) so additions have room to take effect.
    """
    p_loose = _profile(vpip=0.50)
    p_normal = _profile(vpip=0.25)
    r_loose = infer_open_range(p_loose, "UTG")
    r_normal = infer_open_range(p_normal, "UTG")
    assert len(r_loose) > len(r_normal), \
        f"loose range size {len(r_loose)} should exceed normal {len(r_normal)}"
    # Both still include premiums
    assert r_loose.get("AA", 0) > 0
    assert r_normal.get("AA", 0) > 0
    print(f"  ok: loose VPIP widens open range from UTG ({len(r_normal)} -> {len(r_loose)} hands)")

def test_tight_opponent_narrows_range():
    """Low-VPIP opponent gets a narrower open range estimate."""
    p_tight = _profile(vpip=0.10)
    p_normal = _profile(vpip=0.25)
    r_tight = infer_open_range(p_tight, "BTN")
    r_normal = infer_open_range(p_normal, "BTN")
    assert len(r_tight) < len(r_normal), \
        f"tight range size {len(r_tight)} should be less than normal {len(r_normal)}"
    # Both still include premiums
    assert r_tight.get("AA", 0) > 0
    assert r_tight.get("KK", 0) > 0
    print(f"  ok: tight VPIP narrows open range ({len(r_normal)} -> {len(r_tight)} hands)")


def test_borderline_vpip_uses_default():
    """VPIP between gates -> default range unchanged."""
    p = _profile(vpip=0.25)  # right at typical
    r = infer_open_range(p, "BTN")
    expected = assume_villain_open_range("BTN")
    assert r == expected
    print("  ok: borderline VPIP -> default range")


# --- 3bet range inference ----------------------------------------------

def test_no_profile_3bet_uses_default():
    r = infer_3bet_range(None, "BB")
    expected = assume_villain_3bet_range("BB")
    assert r == expected
    print("  ok: no profile -> default 3bet range")


def test_tight_3better_strips_bluffs():
    """Opponent who only 3-bets nuts -> our assumed range strips bluffs."""
    p = _profile(three_bet=0.02)  # very tight 3-bet (only AA/KK)
    r = infer_3bet_range(p, "BB")
    # Bluff hands should be removed
    assert "76s" not in r or r.get("76s", 0) == 0
    assert "A5s" not in r or r.get("A5s", 0) == 0
    # Premium value still in
    assert r.get("AA", 0) > 0
    assert r.get("KK", 0) > 0
    print(f"  ok: tight 3-better range stripped to {len(r)} hands")


def test_loose_3better_adds_value_and_bluffs():
    """Opponent who 3-bets often -> our range adds wider value+bluffs."""
    p = _profile(three_bet=0.15)  # high 3-bet frequency
    r_loose = infer_3bet_range(p, "BB")
    r_normal = infer_3bet_range(_profile(three_bet=0.06), "BB")
    assert len(r_loose) > len(r_normal), \
        f"loose 3-better should have wider range ({len(r_loose)} vs {len(r_normal)})"
    # Premium still there
    assert r_loose.get("AA", 0) > 0
    print(f"  ok: loose 3-better widens range ({len(r_normal)} -> {len(r_loose)})")


def test_borderline_3bet_uses_default():
    """3-bet at typical frequency -> default range."""
    p = _profile(three_bet=0.06)  # right at typical
    r = infer_3bet_range(p, "BB")
    expected = assume_villain_3bet_range("BB")
    assert r == expected
    print("  ok: borderline 3-bet freq -> default range")


def test_unreliable_3bet_uses_default():
    """Unreliable 3-bet stat -> default."""
    p = _profile(hands_dealt=5, three_bet=0.30)  # appears loose but unreliable
    r = infer_3bet_range(p, "BB")
    expected = assume_villain_3bet_range("BB")
    assert r == expected
    print("  ok: unreliable 3-bet -> default range")


# --- 4bet range inference -----------------------------------------------

def test_4bet_range_always_nuts():
    """4-bet range stays tight regardless of profile (small sample)."""
    p_loose = _profile(three_bet=0.20)  # even loose opponent
    r_loose = infer_4bet_range(p_loose)
    r_default = infer_4bet_range(None)
    assert r_loose == r_default
    assert r_default.get("AA", 0) > 0
    assert r_default.get("KK", 0) > 0
    # 4bet ranges should be tight (~5 hands max)
    assert len(r_default) <= 6
    print(f"  ok: 4-bet range stays tight ({len(r_default)} hands)")


# --- top-level dispatcher ----------------------------------------------

def test_dispatcher_routes_to_open():
    """n_preflop_raises=1 -> open_range."""
    r = infer_villain_range_from_action(None, n_preflop_raises=1, villain_position="BTN")
    expected = assume_villain_open_range("BTN")
    assert r == expected
    print("  ok: dispatcher routes 1 raise -> open_range")


def test_dispatcher_routes_to_3bet():
    r = infer_villain_range_from_action(None, n_preflop_raises=2, villain_position="BB")
    expected = assume_villain_3bet_range("BB")
    assert r == expected
    print("  ok: dispatcher routes 2 raises -> 3bet_range")


def test_dispatcher_routes_to_4bet():
    r = infer_villain_range_from_action(None, n_preflop_raises=3, villain_position="MP")
    # 4bet doesn't take a position — just tight
    assert "AA" in r and "KK" in r
    assert len(r) <= 6
    print("  ok: dispatcher routes 3+ raises -> 4bet_range")


def test_dispatcher_zero_raises_uses_open():
    """No raises yet (limped/checked) -> use open as default assumption."""
    r = infer_villain_range_from_action(None, n_preflop_raises=0, villain_position="BTN")
    expected = assume_villain_open_range("BTN")
    assert r == expected
    print("  ok: 0 raises -> open_range fallback")


# --- integration with realistic profiles ------------------------------

def test_integration_aggressor_like_profile():
    """A maniac-like profile (high VPIP, high 3-bet) gets the widest ranges.

    Tested from MP where the open range has room to expand. (BTN's open
    range is already maximally wide for sensible players.)
    """
    p = _profile(
        hands_dealt=100,
        vpip=0.55, pfr=0.45, three_bet=0.18,
        cbet=0.85, fold_to_cbet=0.20, aggression_factor=0.65,
    )
    r_open = infer_open_range(p, "MP")
    r_3bet = infer_3bet_range(p, "BTN")
    # Both should be wider than default
    assert len(r_open) > len(assume_villain_open_range("MP"))
    assert len(r_3bet) > len(assume_villain_3bet_range("BTN"))
    print(f"  ok: maniac profile -> open={len(r_open)}, 3bet={len(r_3bet)}")

def test_integration_nit_like_profile():
    """A nit-like profile (low VPIP, low 3-bet) gets the narrowest ranges."""
    p = _profile(
        hands_dealt=100,
        vpip=0.12, pfr=0.10, three_bet=0.025,
        cbet=0.55, fold_to_cbet=0.65, aggression_factor=0.35,
    )
    r_open = infer_open_range(p, "BTN")
    r_3bet = infer_3bet_range(p, "BB")
    assert len(r_open) < len(assume_villain_open_range("BTN"))
    assert len(r_3bet) < len(assume_villain_3bet_range("BB"))
    # Premiums still there
    assert r_open.get("AA", 0) > 0
    assert r_3bet.get("AA", 0) > 0
    print(f"  ok: nit profile -> open={len(r_open)}, 3bet={len(r_3bet)}")


def main() -> int:
    tests = [
        test_no_profile_uses_default,
        test_unreliable_profile_uses_default,
        test_loose_opponent_widens_range,
        test_tight_opponent_narrows_range,
        test_borderline_vpip_uses_default,
        test_no_profile_3bet_uses_default,
        test_tight_3better_strips_bluffs,
        test_loose_3better_adds_value_and_bluffs,
        test_borderline_3bet_uses_default,
        test_unreliable_3bet_uses_default,
        test_4bet_range_always_nuts,
        test_dispatcher_routes_to_open,
        test_dispatcher_routes_to_3bet,
        test_dispatcher_routes_to_4bet,
        test_dispatcher_zero_raises_uses_open,
        test_integration_aggressor_like_profile,
        test_integration_nit_like_profile,
    ]
    print("[bot2 range_inference tests]")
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