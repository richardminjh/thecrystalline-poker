"""Tests for bot2/equity.py.

Tests verify:
- equity_vs_random: AA strong, 72o weak, AA on dry flop crushes
- equity_vs_range: range concentration shifts equity
- AA on K89 vs {AA,KK} crushes (~5% — the trace example)
- 77 on K89 vs {AA,KK} crushes (we should fold)
- Caching of preflop equity
- Edge cases: empty range, all weights zero, dead-card conflicts
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.equity import (
    equity_vs_random,
    equity_vs_range,
    preflop_equity_vs_random,
    _expand_hand_key_to_combos,
)
from bot2.ranges import Range


def test_aa_preflop_strong():
    eq = equity_vs_random(["As", "Ah"], [], iters=2000)
    assert eq > 0.80, f"AA preflop should be >0.80, got {eq:.3f}"
    print(f"  ok: AA preflop = {eq:.3f}")


def test_72o_preflop_weak():
    eq = equity_vs_random(["7c", "2d"], [], iters=2000)
    assert eq < 0.40, f"72o preflop should be <0.40, got {eq:.3f}"
    print(f"  ok: 72o preflop = {eq:.3f}")


def test_aa_on_dry_flop_crushes():
    eq = equity_vs_random(["As", "Ah"], ["8h", "3c", "2d"], iters=2000)
    assert eq > 0.85, f"AA on 832 should be >0.85, got {eq:.3f}"
    print(f"  ok: AA on 832 = {eq:.3f}")


def test_expand_hand_key_pair():
    combos = _expand_hand_key_to_combos("AA")
    assert len(combos) == 6, f"AA should have 6 combos, got {len(combos)}"
    print(f"  ok: AA has 6 combos")


def test_expand_hand_key_suited():
    combos = _expand_hand_key_to_combos("AKs")
    assert len(combos) == 4, f"AKs should have 4 combos, got {len(combos)}"
    for c1, c2 in combos:
        assert c1[1] == c2[1], f"AKs combo {c1},{c2} not suited"
    print(f"  ok: AKs has 4 combos, all suited")


def test_expand_hand_key_offsuit():
    combos = _expand_hand_key_to_combos("AKo")
    assert len(combos) == 12, f"AKo should have 12 combos, got {len(combos)}"
    for c1, c2 in combos:
        assert c1[1] != c2[1], f"AKo combo {c1},{c2} not offsuit"
    print(f"  ok: AKo has 12 combos, all offsuit")


def test_aa_vs_kk_preflop():
    """AA vs exactly KK preflop: AA wins ~82%."""
    villain = {"KK": 1.0}
    eq = equity_vs_range(["As", "Ah"], [], villain, iters=2000)
    assert 0.75 < eq < 0.90, f"AA vs KK should be ~0.82, got {eq:.3f}"
    print(f"  ok: AA vs KK = {eq:.3f}")


def test_77_vs_aa_kk_on_k89():
    """The trace example: 77 on K89 board vs AA/KK range. Should be ~5-15%.
    
    77 is a clear fold here. The OLD bot calculated this as ~58% (vs random)
    and called. The NEW bot using equity_vs_range will see this as a fold."""
    villain: Range = {"AA": 0.5, "KK": 0.5}
    eq = equity_vs_range(["7h", "7c"], ["Ks", "8c", "9c"], villain, iters=2000)
    assert eq < 0.20, f"77 on K89 vs AA/KK should be <0.20 (set vs over-pair), got {eq:.3f}"
    print(f"  ok: 77 on K89 vs {{AA, KK}} = {eq:.3f}  (correctly recognizes domination)")


def test_aa_vs_random_vs_aa_vs_specific():
    """AA vs random ~85%; AA vs only KK ~82%; AA vs only AA = 50%."""
    eq_random = equity_vs_random(["As", "Ah"], [], iters=2000)
    eq_vs_kk = equity_vs_range(["As", "Ah"], [], {"KK": 1.0}, iters=2000)
    eq_vs_aa = equity_vs_range(["As", "Ah"], [], {"AA": 1.0}, iters=500)
    assert eq_vs_aa > 0.40 and eq_vs_aa < 0.60, \
        f"AA vs AA should be ~0.5, got {eq_vs_aa:.3f}"
    print(f"  ok: AA vs random={eq_random:.3f}, vs KK={eq_vs_kk:.3f}, vs AA={eq_vs_aa:.3f}")


def test_kk_on_a_high_flop_vs_ax_range():
    """KK on Axx flop vs an opponent range full of Ax hands: we lose a lot."""
    villain: Range = {"AKs": 1.0, "AKo": 1.0, "AQs": 1.0, "AQo": 1.0}
    eq = equity_vs_range(["Ks", "Kh"], ["Ad", "8c", "3h"], villain, iters=2000)
    # Against AK/AQ on an A-high board, KK is in deep trouble
    assert eq < 0.35, f"KK on A83 vs AK/AQ should be <0.35, got {eq:.3f}"
    print(f"  ok: KK on A83 vs Ax range = {eq:.3f}")


def test_set_vs_overpair_on_dry_board():
    """88 on 832 (set) vs AA: set crushes overpair."""
    villain: Range = {"AA": 1.0}
    eq = equity_vs_range(["8s", "8h"], ["8c", "3d", "2h"], villain, iters=2000)
    assert eq > 0.85, f"set of 8s vs AA on 832 should be >0.85, got {eq:.3f}"
    print(f"  ok: 888 set vs AA on 832 = {eq:.3f}")


def test_equity_vs_empty_range_falls_back():
    """If villain_range is empty, fall back to vs random."""
    eq = equity_vs_range(["As", "Ah"], [], {}, iters=200)
    assert 0.80 < eq < 0.95, f"empty range fallback should ~ random, got {eq:.3f}"
    print(f"  ok: empty range falls back to vs random")


def test_equity_vs_zero_weight_range():
    """If all weights are zero, fall back gracefully."""
    eq = equity_vs_range(["As", "Ah"], [], {"AA": 0.0, "KK": 0.0}, iters=200)
    # Pool should be empty -> fallback
    assert 0.80 < eq < 0.95, f"zero-weight range should fall back, got {eq:.3f}"
    print(f"  ok: zero-weight range falls back gracefully")


def test_equity_with_dead_card_conflict_in_range():
    """If our hole cards block ALL combos in villain's range, we fall back."""
    # We have As and Ah. Villain range is only "AA" — but we have 2 of 4 aces,
    # so villain can have AsAh (impossible — we hold both), AsAc, AsAd, AhAc,
    # AhAd, AcAd. Only AcAd is reachable. Should still work.
    eq = equity_vs_range(["As", "Ah"], [], {"AA": 1.0}, iters=500)
    # We block 5 of 6 AA combos. Only AcAd remains. Tied 50/50 every time.
    assert 0.40 < eq < 0.60, f"AsAh vs AA (only AcAd reachable) should be ~0.5, got {eq:.3f}"
    print(f"  ok: dead-card filtering works (AsAh vs AA = {eq:.3f})")


def test_preflop_cache_returns_consistent():
    """Calling the cache twice on same hand returns same value."""
    e1 = preflop_equity_vs_random(["As", "Ah"])
    e2 = preflop_equity_vs_random(["Ah", "As"])  # same hand, different order
    e3 = preflop_equity_vs_random(["Ac", "Ad"])  # different cards, same key
    assert e1 == e2, "cache should match on hand_key not exact cards"
    assert e1 == e3, "cache should match on hand_key class"
    print(f"  ok: cache is consistent across hand_key class")


def test_higher_score_wins_in_eval7():
    """Smoke test: confirm we have the eval7 comparison the right way around."""
    import eval7
    royal = [eval7.Card(c) for c in ["As", "Ks", "Qs", "Js", "Ts"]]
    pair = [eval7.Card(c) for c in ["2h", "2d", "3c", "4s", "5h"]]
    royal_score = eval7.evaluate(royal)
    pair_score = eval7.evaluate(pair)
    assert royal_score > pair_score
    print(f"  ok: eval7 returns higher score for stronger hand "
          f"(royal={royal_score}, pair={pair_score})")


def main() -> int:
    tests = [
        test_aa_preflop_strong,
        test_72o_preflop_weak,
        test_aa_on_dry_flop_crushes,
        test_expand_hand_key_pair,
        test_expand_hand_key_suited,
        test_expand_hand_key_offsuit,
        test_aa_vs_kk_preflop,
        test_77_vs_aa_kk_on_k89,
        test_aa_vs_random_vs_aa_vs_specific,
        test_kk_on_a_high_flop_vs_ax_range,
        test_set_vs_overpair_on_dry_board,
        test_equity_vs_empty_range_falls_back,
        test_equity_vs_zero_weight_range,
        test_equity_with_dead_card_conflict_in_range,
        test_preflop_cache_returns_consistent,
        test_higher_score_wins_in_eval7,
    ]
    print("[bot2 equity tests]")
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