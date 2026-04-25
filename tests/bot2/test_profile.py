"""Tests for bot2/opponent/profile.py — Bayesian posterior estimates."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.opponent.stats import StatTracker, SeatCounts
from bot2.opponent.profile import OpponentProfile, ProfileTable, RELIABLE_THRESHOLD


def _open_fold_log(opener_seat: int = 2):
    """One hand: opener_seat opens, all others fold."""
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": opener_seat, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "fold", "amount": 0},
    ]


def test_zero_observations_returns_prior():
    """With zero data, profile reflects population priors."""
    counts = SeatCounts()
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    assert abs(p.vpip - 0.25) < 0.01, f"VPIP prior should be 0.25, got {p.vpip}"
    assert abs(p.pfr - 0.18) < 0.01, f"PFR prior should be 0.18, got {p.pfr}"
    assert abs(p.cbet - 0.65) < 0.01, f"cbet prior should be 0.65, got {p.cbet}"
    assert abs(p.fold_to_cbet - 0.45) < 0.01
    print("  ok: zero observations -> prior means")


def test_zero_observations_unreliable():
    """All reliability flags False with no data."""
    counts = SeatCounts()
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    assert p.vpip_reliable is False
    assert p.pfr_reliable is False
    assert p.cbet_reliable is False
    assert p.aggression_reliable is False
    print("  ok: all stats unreliable at zero observations")


def test_few_observations_close_to_prior():
    """5 observations of high VPIP barely moves the posterior."""
    t = StatTracker()
    # 5 hands where seat 2 raised every time
    for _ in range(5):
        t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    # Raw frequency would be 1.0. Bayesian estimate should still be near 0.25-0.4.
    assert 0.25 < p.vpip < 0.45, f"5 hands of VPIP=1 should still be near prior, got {p.vpip}"
    print(f"  ok: 5 obs of VPIP=1 -> Bayesian estimate {p.vpip:.3f}")


def test_many_observations_moves_to_data():
    """50 observations of high VPIP shifts posterior meaningfully."""
    t = StatTracker()
    for _ in range(50):
        t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    # 50 hands where seat raised every time, prior strength 40.
    # posterior = (10 + 50) / (40 + 50) = 0.667
    assert 0.55 < p.vpip < 0.75, f"50 obs of VPIP=1 should be ~0.66, got {p.vpip}"
    print(f"  ok: 50 obs of VPIP=1 -> Bayesian estimate {p.vpip:.3f}")


def test_reliability_flag_transitions():
    """Reliable flag flips True at threshold."""
    t = StatTracker()
    # Just below threshold: not reliable
    for _ in range(RELIABLE_THRESHOLD - 1):
        t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    assert p.vpip_reliable is False
    # At threshold: reliable
    t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    assert p.vpip_reliable is True
    print(f"  ok: VPIP reliable flips at {RELIABLE_THRESHOLD} observations")


def test_high_vpip_no_pfr_is_passive():
    """Seat that calls a lot but rarely raises -> high VPIP, low PFR."""
    t = StatTracker()
    for _ in range(50):
        log = [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 2, "action": "raise", "amount": 250},
            {"seat": 0, "action": "fold", "amount": 0},
            {"seat": 1, "action": "call", "amount": 150},  # seat 1 calls every time
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 2, "action": "check", "amount": 0},
        ]
        t.observe_hand(log, n_players=3)
    p = OpponentProfile.from_counts(seat=1, counts=t.counts(1))
    assert p.vpip > p.pfr, f"VPIP {p.vpip} should be > PFR {p.pfr}"
    assert p.pfr < 0.20, f"low pfr expected, got {p.pfr}"
    print(f"  ok: passive caller has VPIP {p.vpip:.2f} > PFR {p.pfr:.2f}")


def test_cbet_reliable_after_15_cbet_opps():
    """C-bet reliability flips after 15 cbet opportunities, not 15 hands."""
    t = StatTracker()
    # 5 hands where opp opens but never gets to flop (BB folds)
    for _ in range(5):
        t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    assert p.cbet_reliable is False, "no cbet opps yet"

    # 16 hands where opp opens, BB calls, opp gets cbet opp
    cbet_log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "raise", "amount": 250},
        {"seat": 0, "action": "fold", "amount": 0},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "bet", "amount": 300},
        {"seat": 1, "action": "fold", "amount": 0},
    ]
    for _ in range(16):
        t.observe_hand(cbet_log, n_players=3)
    p = OpponentProfile.from_counts(seat=2, counts=t.counts(2))
    assert p.cbet_reliable is True
    assert p.cbet > 0.7, f"opp cbets 100% of opps, posterior should be high, got {p.cbet}"
    print(f"  ok: cbet reliable after 16 opps, posterior {p.cbet:.2f}")


def test_archetype_unknown_with_low_data():
    counts = SeatCounts()
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    assert p.archetype() == "unknown", f"unreliable -> unknown, got {p.archetype()}"
    print("  ok: low data -> archetype 'unknown'")


def test_archetype_maniac():
    """High VPIP + high aggression = maniac."""
    counts = SeatCounts(
        hands_dealt=50,
        hands_voluntary=40,
        hands_pfr=35,
        postflop_actions=40,
        postflop_aggressive=30,
    )
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    arche = p.archetype()
    assert arche == "maniac", f"expected maniac, got {arche}"
    print(f"  ok: maniac archetype detected (VPIP={p.vpip:.2f}, AF={p.aggression_factor:.2f})")


def test_archetype_tag():
    """Low VPIP + high PFR/VPIP = TAG."""
    counts = SeatCounts(
        hands_dealt=50,
        hands_voluntary=10,    # 20% raw VPIP
        hands_pfr=8,           # 80% of VPIP
        postflop_actions=20,
        postflop_aggressive=8,
    )
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    arche = p.archetype()
    assert arche == "tag", f"expected tag, got {arche}"
    print(f"  ok: TAG archetype detected (VPIP={p.vpip:.2f}, PFR={p.pfr:.2f})")


def test_archetype_calling_station():
    """High VPIP + low aggression = calling station."""
    counts = SeatCounts(
        hands_dealt=50,
        hands_voluntary=25,
        hands_pfr=5,
        postflop_actions=40,
        postflop_aggressive=4,  # very passive
    )
    p = OpponentProfile.from_counts(seat=2, counts=counts)
    arche = p.archetype()
    assert arche == "calling_station", f"expected calling_station, got {arche}"
    print(f"  ok: calling_station archetype detected (VPIP={p.vpip:.2f}, AF={p.aggression_factor:.2f})")


def test_profile_table_from_tracker():
    """ProfileTable.from_tracker builds profiles for every seen seat."""
    t = StatTracker()
    t.observe_hand(_open_fold_log(opener_seat=2), n_players=3)
    table = ProfileTable.from_tracker(t)
    assert table.get(2) is not None
    assert table.get(0) is not None  # SB folded but was dealt
    assert table.get(1) is not None
    assert table.get(99) is None  # never seen
    print(f"  ok: ProfileTable.from_tracker covers all seen seats")


def test_profile_table_empty_tracker():
    t = StatTracker()
    table = ProfileTable.from_tracker(t)
    assert table.all_seats() == []
    print("  ok: empty tracker -> empty profile table")


def test_fold_to_cbet_uses_faced_cbet_count():
    """Fold-to-cbet reliability is based on faced_cbet, not hands_dealt."""
    counts = SeatCounts(hands_dealt=100, faced_cbet=2, folded_to_cbet=1)
    p = OpponentProfile.from_counts(seat=1, counts=counts)
    # Despite 100 hands, only 2 c-bet faces -> not reliable
    assert p.fold_to_cbet_reliable is False
    print("  ok: fold_to_cbet reliability uses faced_cbet count")


def test_extreme_data_doesnt_overflow_posterior():
    """1000 hands of pure aggression doesn't break the math."""
    counts = SeatCounts(
        hands_dealt=1000,
        hands_voluntary=900,
        hands_pfr=800,
    )
    p = OpponentProfile.from_counts(seat=1, counts=counts)
    assert 0.85 < p.vpip < 0.95, f"VPIP from 900/1000 should approach 0.9, got {p.vpip}"
    assert p.vpip <= 1.0
    print(f"  ok: large samples produce well-formed posteriors (vpip={p.vpip:.3f})")


def main() -> int:
    tests = [
        test_zero_observations_returns_prior,
        test_zero_observations_unreliable,
        test_few_observations_close_to_prior,
        test_many_observations_moves_to_data,
        test_reliability_flag_transitions,
        test_high_vpip_no_pfr_is_passive,
        test_cbet_reliable_after_15_cbet_opps,
        test_archetype_unknown_with_low_data,
        test_archetype_maniac,
        test_archetype_tag,
        test_archetype_calling_station,
        test_profile_table_from_tracker,
        test_profile_table_empty_tracker,
        test_fold_to_cbet_uses_faced_cbet_count,
        test_extreme_data_doesnt_overflow_posterior,
    ]
    print("[bot2 profile tests]")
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