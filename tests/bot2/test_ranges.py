"""Tests for bot2/ranges.py — preflop range tables.

Tests verify:
- Hand key normalization
- Range structure (no invalid keys, no zero weights)
- Range tightness ordering (UTG < MP < CO < BTN, etc.)
- Premium hands appear in tight ranges
- Stack depth modifies ranges correctly
- Push-fold ranges shrink with shorter stacks (per position)
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.ranges import (
    hand_key,
    all_hand_keys,
    open_range,
    call_open_range,
    three_bet_range,
    call_3bet_range,
    four_bet_range,
    call_4bet_range,
    shoving_range,
    assume_villain_open_range,
    assume_villain_3bet_range,
    stack_depth_class,
    normalize,
)


def test_hand_key_pair():
    assert hand_key(["As", "Ah"]) == "AA"
    assert hand_key(["Ah", "As"]) == "AA"
    assert hand_key(["2s", "2c"]) == "22"
    print("  ok: pair hand keys")


def test_hand_key_suited():
    assert hand_key(["As", "Ks"]) == "AKs"
    assert hand_key(["Ks", "As"]) == "AKs"
    assert hand_key(["2c", "7c"]) == "72s"
    print("  ok: suited hand keys")


def test_hand_key_offsuit():
    assert hand_key(["As", "Kh"]) == "AKo"
    assert hand_key(["Kh", "As"]) == "AKo"
    assert hand_key(["2c", "7d"]) == "72o"
    print("  ok: offsuit hand keys")


def test_all_hand_keys_complete():
    keys = all_hand_keys()
    assert len(keys) == 169, f"expected 169, got {len(keys)}"
    assert "AA" in keys
    assert "72o" in keys
    assert "AKs" in keys
    assert "22" in keys
    print(f"  ok: 169 canonical hand keys")


def test_stack_depth_class():
    assert stack_depth_class(100) == "deep"
    assert stack_depth_class(50) == "deep"
    assert stack_depth_class(49) == "medium"
    assert stack_depth_class(20) == "medium"
    assert stack_depth_class(19) == "short"
    assert stack_depth_class(10) == "short"
    assert stack_depth_class(9) == "critical"
    assert stack_depth_class(0) == "critical"
    print("  ok: stack depth thresholds")


def test_open_range_has_premium():
    """Every position's open range includes the premiums."""
    for pos in ("UTG", "MP", "CO", "BTN", "SB"):
        r = open_range(pos, eff_stack_bb=100)
        assert r.get("AA", 0) > 0, f"{pos} should open AA"
        assert r.get("KK", 0) > 0, f"{pos} should open KK"
        assert r.get("AKs", 0) > 0, f"{pos} should open AKs"
    print("  ok: every open range contains premiums")


def test_open_range_widens_with_position():
    """BTN should be wider than UTG, CO between."""
    utg = open_range("UTG", 100)
    co = open_range("CO", 100)
    btn = open_range("BTN", 100)
    assert len(utg) < len(co) < len(btn), f"UTG={len(utg)}, CO={len(co)}, BTN={len(btn)}"
    # UTG range should be subset of CO (subset of BTN)
    for k in utg:
        assert k in co, f"{k} in UTG but not CO"
        assert k in btn, f"{k} in UTG but not BTN"
    print(f"  ok: opens widen by position (UTG={len(utg)}, CO={len(co)}, BTN={len(btn)})")


def test_open_range_excludes_trash():
    """Even BTN should not open 72o, 83o, etc."""
    btn = open_range("BTN", 100)
    trash = ["72o", "83o", "94o", "T2o", "Q2o", "J2o", "62o"]
    for t in trash:
        assert btn.get(t, 0) == 0, f"BTN should not open {t}"
    print(f"  ok: BTN excludes trash hands")


def test_bb_doesnt_open():
    """If everyone folds to BB, hand is over (no opening from BB)."""
    bb = open_range("BB", 100)
    assert len(bb) == 0
    print("  ok: BB has no open range")


def test_open_range_tightens_with_stack_depth():
    """Medium stacks should open fewer hands than deep."""
    btn_deep = open_range("BTN", 100)
    btn_medium = open_range("BTN", 30)
    btn_short = open_range("BTN", 12)
    assert len(btn_short) <= len(btn_medium) < len(btn_deep), \
        f"deep={len(btn_deep)}, med={len(btn_medium)}, short={len(btn_short)}"
    # Premiums should still be there
    assert btn_short.get("AA", 0) > 0
    assert btn_medium.get("AA", 0) > 0
    print(f"  ok: opens tighten by depth (deep={len(btn_deep)}, med={len(btn_medium)}, short={len(btn_short)})")


def test_call_open_includes_set_miners():
    """Pocket pairs should be in calling ranges (set mining EV)."""
    btn_call = call_open_range("BTN", "UTG", 100)
    for pp in ("88", "77", "66"):
        assert btn_call.get(pp, 0) > 0, f"BTN should call UTG open with {pp}"
    print("  ok: call ranges include set-mining pairs")


def test_bb_defends_wider_than_co():
    """BB defends wider than CO does because of pot odds."""
    bb_def = call_open_range("BB", "CO", 100)
    co_def = call_open_range("CO", "BTN", 100)
    assert len(bb_def) > len(co_def), f"BB={len(bb_def)}, CO={len(co_def)}"
    print(f"  ok: BB defends wider (BB={len(bb_def)} vs CO={len(co_def)})")


def test_three_bet_includes_value():
    """3-bet ranges always include the premium value."""
    r = three_bet_range("BTN", "CO", 100)
    for h in ("AA", "KK", "QQ", "AKs"):
        assert r.get(h, 0) > 0, f"3-bet should include {h}"
    print("  ok: 3-bet range includes premium value")


def test_three_bet_against_utg_tighter_than_against_btn():
    """We 3-bet less wide vs UTG opens than vs BTN/CO opens."""
    vs_utg = three_bet_range("BB", "UTG", 100)
    vs_btn = three_bet_range("BB", "BTN", 100)
    assert len(vs_utg) <= len(vs_btn), f"vs UTG={len(vs_utg)}, vs BTN={len(vs_btn)}"
    print(f"  ok: 3-bet vs UTG ({len(vs_utg)}) is tighter than vs BTN ({len(vs_btn)})")


def test_call_3bet_excludes_77():
    """We discussed: 77 should fold to 3-bets, not call. Check this."""
    r = call_3bet_range("BTN", "BB", 100)
    assert r.get("77", 0) == 0, "77 should fold to 3-bets"
    assert r.get("66", 0) == 0
    assert r.get("AQs", 0) > 0, "AQs should call 3-bets"
    print("  ok: call_3bet excludes small pairs")


def test_4bet_is_tight():
    """Default 4-bet ranges are value-only; light 4-bets are profile-gated."""
    r = four_bet_range("UTG", "BTN", 100)
    # Should be a small range
    assert len(r) <= 6
    assert r.get("AA", 0) > 0
    assert r.get("KK", 0) > 0
    assert r.get("AKs", 0) == 0
    assert r.get("A5s", 0) == 0
    print(f"  ok: 4-bet range is tight ({len(r)} hands)")


def test_call_4bet_is_tighter():
    """Call vs 4-bet should be the absolute nuts."""
    r = call_4bet_range("BTN", "UTG", 100)
    assert len(r) <= 4
    print(f"  ok: call_4bet is very tight ({len(r)} hands)")


def test_shoving_range_widens_with_shorter_stack():
    """5bb shove range > 10bb shove range (per BTN)."""
    btn_5bb = shoving_range(5, "BTN")
    btn_10bb = shoving_range(10, "BTN")
    assert len(btn_5bb) >= len(btn_10bb), f"5bb={len(btn_5bb)}, 10bb={len(btn_10bb)}"
    # Both should include premiums
    assert btn_5bb.get("AA", 0) > 0
    assert btn_10bb.get("AA", 0) > 0
    print(f"  ok: shoving range widens at shorter stacks (5bb={len(btn_5bb)}, 10bb={len(btn_10bb)})")


def test_shoving_range_tighter_in_ep():
    """5bb UTG shove tighter than 5bb BTN shove."""
    utg_5bb = shoving_range(5, "UTG")
    btn_5bb = shoving_range(5, "BTN")
    assert len(utg_5bb) <= len(btn_5bb), f"UTG={len(utg_5bb)}, BTN={len(btn_5bb)}"
    print(f"  ok: UTG shove ({len(utg_5bb)}) tighter than BTN ({len(btn_5bb)})")


def test_assume_villain_open_returns_valid_range():
    for pos in ("UTG", "MP", "CO", "BTN", "SB"):
        r = assume_villain_open_range(pos)
        assert len(r) > 0
        assert r.get("AA", 0) > 0
    print("  ok: villain open assumptions valid")


def test_assume_villain_3bet_includes_value_and_bluffs():
    r = assume_villain_3bet_range("BB")
    assert r.get("AA", 0) > 0
    assert r.get("A5s", 0) > 0  # bluff combo
    print("  ok: villain 3-bet range has value+bluffs")


def test_all_range_keys_are_canonical():
    """No range should contain malformed hand keys."""
    valid = set(all_hand_keys())
    ranges_to_check = [
        open_range("BTN", 100),
        open_range("UTG", 100),
        call_open_range("BB", "BTN", 100),
        three_bet_range("BTN", "CO", 100),
        four_bet_range("BTN", "UTG", 100),
        shoving_range(5, "BTN"),
        shoving_range(10, "BTN"),
    ]
    for r in ranges_to_check:
        for k in r.keys():
            assert k in valid, f"invalid key {k!r} in range"
    print("  ok: all range keys are canonical")


def test_normalize_drops_zeros():
    r = {"AA": 1.0, "KK": 0.0, "QQ": 0.5}
    out = normalize(r)
    assert "AA" in out
    assert "KK" not in out
    assert out["QQ"] == 0.5
    print("  ok: normalize drops zero weights")


def test_normalize_clamps_weights():
    r = {"AA": 1.5, "KK": -0.2, "QQ": 0.5}
    out = normalize(r)
    assert out["AA"] == 1.0
    assert "KK" not in out  # negative -> dropped via the > 0 filter
    assert out["QQ"] == 0.5
    print("  ok: normalize clamps weights to [0, 1]")


def main() -> int:
    tests = [
        test_hand_key_pair,
        test_hand_key_suited,
        test_hand_key_offsuit,
        test_all_hand_keys_complete,
        test_stack_depth_class,
        test_open_range_has_premium,
        test_open_range_widens_with_position,
        test_open_range_excludes_trash,
        test_bb_doesnt_open,
        test_open_range_tightens_with_stack_depth,
        test_call_open_includes_set_miners,
        test_bb_defends_wider_than_co,
        test_three_bet_includes_value,
        test_three_bet_against_utg_tighter_than_against_btn,
        test_call_3bet_excludes_77,
        test_4bet_is_tight,
        test_call_4bet_is_tighter,
        test_shoving_range_widens_with_shorter_stack,
        test_shoving_range_tighter_in_ep,
        test_assume_villain_open_returns_valid_range,
        test_assume_villain_3bet_includes_value_and_bluffs,
        test_all_range_keys_are_canonical,
        test_normalize_drops_zeros,
        test_normalize_clamps_weights,
    ]
    print("[bot2 ranges tests]")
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
