"""Tests for bot2/opponent/stats.py — the frequency tracker.

We test by constructing realistic action logs and checking the resulting
counters. Each test isolates one statistic.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from bot2.opponent.stats import StatTracker, SeatCounts


def _empty():
    """Helper: initialize a tracker."""
    return StatTracker()


# --- VPIP / PFR ----------------------------------------------------------

def test_blinds_only_no_voluntary():
    """If everyone folds preflop, no one is VPIP except seat that opened."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "fold", "amount": 0},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "fold", "amount": 0},  # uncommon, but engine might emit
    ]
    t.observe_hand(log, n_players=3)
    # No raises, no calls -> nobody VPIP
    for s in (0, 1, 2):
        assert t.counts(s).hands_voluntary == 0, f"seat {s} unexpectedly VPIP"
    print("  ok: blinds + folds = no VPIP")


def test_open_raise_marks_pfr():
    """A single open-raise marks the raiser as PFR."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).hands_voluntary == 1
    assert t.counts(2).hands_pfr == 1
    assert t.counts(0).hands_voluntary == 0
    assert t.counts(0).hands_pfr == 0
    print("  ok: open-raise -> PFR for opener only")


def test_call_open_is_vpip_not_pfr():
    """Calling an open is VPIP but not PFR."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(1).hands_voluntary == 1, "BB called -> VPIP"
    assert t.counts(1).hands_pfr == 0, "BB called -> not PFR"
    print("  ok: BB call -> VPIP, not PFR")


def test_3bet_marks_3bet_and_pfr():
    """3-better is PFR and 3-bet."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 750},
        {"seat": 2, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(1).hands_3bet == 1
    assert t.counts(1).hands_pfr == 1
    assert t.counts(2).hands_3bet == 0
    assert t.counts(2).hands_pfr == 1, "opener also PFR"
    print("  ok: 3-better gets 3bet+PFR, opener PFR only")


def test_4bet_marks_4bet():
    """4-better is marked 4bet."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 750},
        {"seat": 2, "action": "raise", "amount": 1750},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).hands_4bet == 1
    print("  ok: 4-better marked")


# --- facing 3-bet ---------------------------------------------------------

def test_opener_folds_to_3bet():
    """Opener folds to 3-bet -> faced_3bet=1, folded_to_3bet=1."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 750},
        {"seat": 2, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).faced_3bet == 1
    assert t.counts(2).folded_to_3bet == 1
    assert t.counts(2).called_3bet == 0
    assert t.counts(2).four_bet_response == 0
    print("  ok: opener folds to 3-bet")


def test_opener_calls_3bet():
    """Opener calls 3-bet -> faced_3bet=1, called_3bet=1."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 750},
        {"seat": 2, "action": "call", "amount": 500},
        # Then to flop, but we don't care for this test
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).faced_3bet == 1
    assert t.counts(2).called_3bet == 1
    print("  ok: opener calls 3-bet")


def test_opener_4bets_3bet():
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 750},
        {"seat": 2, "action": "raise", "amount": 1750},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).faced_3bet == 1
    assert t.counts(2).four_bet_response == 1
    print("  ok: opener 4-bets the 3-bet")


# --- c-bet ----------------------------------------------------------------

def test_pfa_cbets_flop():
    """Preflop raiser bets the flop -> cbet=1, cbet_opportunities=1."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        # Flop — BB checks, PFA bets
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).cbet_opportunities == 1
    assert t.counts(2).cbets == 1
    print("  ok: PFA c-bets flop")


def test_pfa_checks_back_flop():
    """Preflop raiser gets check action and checks back -> cbet_opp=1, cbets=0."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        # Flop — BB checks, PFA checks back
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
        # Turn — both check
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
        # River — both check
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).cbet_opportunities == 1
    assert t.counts(2).cbets == 0
    print("  ok: PFA checks back flop -> opp=1, bets=0")


def test_caller_folds_to_cbet():
    """Non-PFA folds to flop bet -> faced_cbet=1, folded_to_cbet=1."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(1).faced_cbet == 1
    assert t.counts(1).folded_to_cbet == 1
    print("  ok: caller folds to c-bet")


def test_caller_calls_cbet():
    """Non-PFA calls flop bet -> faced_cbet=1, folded_to_cbet=0."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "call", "amount": 300},
        # Turn — both check
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
        # River — both check
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(1).faced_cbet == 1
    assert t.counts(1).folded_to_cbet == 0
    print("  ok: caller calls c-bet (faced=1, folded=0)")


# --- turn / river bets ----------------------------------------------------

def test_pfa_double_barrels():
    """PFA bets flop + turn -> turn_bet_opp=1, turn_bets=1."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "call", "amount": 300},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 600},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    assert t.counts(2).cbets == 1
    assert t.counts(2).turn_bet_opportunities == 1
    assert t.counts(2).turn_bets == 1
    print("  ok: double-barrel detected")


# --- aggression ----------------------------------------------------------

def test_aggression_factor():
    """A bot that bets always vs one that calls always."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        # Flop: seat 2 bets, seat 1 calls. Turn: seat 2 bets, seat 1 calls.
        # River: seat 2 bets, seat 1 calls.
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "call", "amount": 300},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 600},
        {"seat": 1, "action": "call", "amount": 600},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 1000},
        {"seat": 1, "action": "call", "amount": 1000},
    ]
    t.observe_hand(log, n_players=3)
    # Seat 2: 3 bets, 0 calls/checks postflop -> 3/3 aggressive
    assert t.counts(2).postflop_actions == 3
    assert t.counts(2).postflop_aggressive == 3
    # Seat 1: 3 checks + 3 calls = 6 actions, 0 aggressive
    assert t.counts(1).postflop_actions == 6
    assert t.counts(1).postflop_aggressive == 0
    print("  ok: aggression counted correctly")


# --- multiple hands ------------------------------------------------------

def test_counters_accumulate_across_hands():
    """Counters add up across multiple hands."""
    t = _empty()
    log1 = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    log2 = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "call", "amount": 200},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    t.observe_hand(log1, n_players=3)
    t.observe_hand(log2, n_players=3)
    assert t.counts(2).hands_pfr == 2
    assert t.counts(0).hands_voluntary == 1
    assert t.counts(0).hands_dealt == 2
    assert t.counts(2).hands_dealt == 2
    print("  ok: counters accumulate across hands")


def test_no_action_seat_not_recorded():
    """A seat that did nothing in the hand isn't recorded."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
    ]
    t.observe_hand(log, n_players=6)
    # Seats 2-5 didn't act; they shouldn't appear
    assert 2 not in t.seat_counts
    assert 3 not in t.seat_counts
    print("  ok: silent seats not recorded")


# --- edge cases ----------------------------------------------------------

def test_empty_log_does_nothing():
    t = _empty()
    t.observe_hand([], n_players=2)
    assert len(t.seat_counts) == 0
    print("  ok: empty log handled")


def test_all_fold_no_pfa():
    """Limped pot — no preflop aggressor."""
    t = _empty()
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "call", "amount": 100},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "check", "amount": 0},
        # Flop checks
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "check", "amount": 0},
    ]
    t.observe_hand(log, n_players=3)
    # No PFA -> no c-bet opportunities
    for s in (0, 1, 2):
        assert t.counts(s).cbet_opportunities == 0
    print("  ok: limped pot has no PFA c-bet opp")


def main() -> int:
    tests = [
        test_blinds_only_no_voluntary,
        test_open_raise_marks_pfr,
        test_call_open_is_vpip_not_pfr,
        test_3bet_marks_3bet_and_pfr,
        test_4bet_marks_4bet,
        test_opener_folds_to_3bet,
        test_opener_calls_3bet,
        test_opener_4bets_3bet,
        test_pfa_cbets_flop,
        test_pfa_checks_back_flop,
        test_caller_folds_to_cbet,
        test_caller_calls_cbet,
        test_pfa_double_barrels,
        test_aggression_factor,
        test_counters_accumulate_across_hands,
        test_no_action_seat_not_recorded,
        test_empty_log_does_nothing,
        test_all_fold_no_pfa,
    ]
    print("[bot2 stats tests]")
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