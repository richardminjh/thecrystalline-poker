"""Regression tests for bot/eval/equity.py.

These tests assert that equity_vs_random returns the actual win probability,
not its inverse. AA preflop should be ~85% to win, not ~15%.

If these fail, the equity comparison in equity.py is inverted — see the
investigation in docs/decisions/DECISION_LOG.md (TBC).
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from bot.eval.equity import equity_vs_random, preflop_equity


def test_aa_preflop_is_strong():
    """AA vs random hand preflop wins ~85% of the time."""
    eq = equity_vs_random(["As", "Ah"], [], iters=2000)
    assert eq > 0.80, f"AA should win >80% vs random, got {eq:.3f}"
    print(f"  ok: AA preflop equity = {eq:.3f}")


def test_72o_preflop_is_weak():
    """72o vs random hand preflop wins ~32% of the time."""
    eq = equity_vs_random(["7c", "2d"], [], iters=2000)
    assert eq < 0.40, f"72o should win <40% vs random, got {eq:.3f}"
    print(f"  ok: 72o preflop equity = {eq:.3f}")


def test_set_on_dry_flop_is_strong():
    """Set of aces on a dry flop wins ~92%+ vs random."""
    eq = equity_vs_random(["As", "Ah"], ["8h", "3c", "2d"], iters=2000)
    assert eq > 0.85, f"AA on 832 should win >85%, got {eq:.3f}"
    print(f"  ok: AA on 832 equity = {eq:.3f}")


def test_preflop_cache_matches_function():
    """preflop_equity (cached) and equity_vs_random should agree on AA."""
    cached = preflop_equity(["As", "Ah"])
    direct = equity_vs_random(["As", "Ah"], [], iters=2000)
    diff = abs(cached - direct)
    assert diff < 0.05, f"cache vs direct diff = {diff:.3f}"
    assert cached > 0.80, f"cached AA equity should be >80%, got {cached:.3f}"
    print(f"  ok: AA cached={cached:.3f} direct={direct:.3f}")


def main() -> int:
    failed = 0
    print("[equity regression]")
    for test in (
        test_aa_preflop_is_strong,
        test_72o_preflop_is_weak,
        test_set_on_dry_flop_is_strong,
        test_preflop_cache_matches_function,
    ):
        try:
            test()
        except AssertionError as e:
            print(f"  FAIL: {test.__name__}: {e}")
            failed += 1
    print()
    if failed:
        print(f"{failed} TEST(S) FAILED")
        return 1
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())