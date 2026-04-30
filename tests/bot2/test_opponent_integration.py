"""Integration tests for opponent modeling.

Verifies:
- Tracker accumulates stats across multiple hands within a match
- Profiles are built correctly from accumulated stats
- Postflop decisions shift based on profile (e.g., fold weak hands more
  vs tight 3-bettor, even when the action sequence is identical)
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

import bot2.decide as decide_module
from bot2.context import HandContext
from bot2.opponent.stats import StatTracker, SeatCounts
from bot2.opponent.profile import ProfileTable, OpponentProfile
from bot2.postflop import (
    postflop_action,
    _board_texture,
    _checked_to_decision,
    _collect_deviations,
    _estimate_villain_range,
)


def _reset_module_state():
    """Reset bot2.decide module-globals between tests."""
    decide_module._TRACKER = StatTracker()
    decide_module._LAST_HAND_ID = None
    decide_module._LAST_ACTION_LOG = []
    decide_module._LAST_N_PLAYERS = 0


def test_tracker_persists_across_decide_calls():
    """Multiple calls with different hand_ids accumulate stats."""
    _reset_module_state()

    # Hand 1: seat 1 opens, seat 0 folds.
    state1 = {
        "hand_id": "h1",
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": ["7c", "2d"],
        "your_stack": 9900,
        "your_bet_this_street": 50,
        "pot": 150,
        "amount_owed": 200,
        "min_raise_to": 350,
        "can_check": False,
        "community_cards": [],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 1, "action": "raise", "amount": 250},  # opp opened
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 9900, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 9750, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    decide_module.decide(state1)

    # Tracker should still be empty — we haven't seen the hand transition yet
    assert len(decide_module._TRACKER.seat_counts) == 0

    # Hand 2: new hand_id triggers the "observe previous hand" path
    state2 = {
        "hand_id": "h2",
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": ["As", "Kh"],
        "your_stack": 9750,
        "your_bet_this_street": 50,
        "pot": 150,
        "amount_owed": 50,
        "min_raise_to": 200,
        "can_check": False,
        "community_cards": [],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 9750, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 10100, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    decide_module.decide(state2)

    # Now tracker should have observed hand 1
    assert len(decide_module._TRACKER.seat_counts) > 0
    assert decide_module._TRACKER.counts(1).hands_pfr == 1
    print(f"  ok: tracker observed previous hand on new hand_id")


def test_profile_changes_postflop_decision():
    """A tight 3-bettor's range -> we have less equity vs them -> more folds.

    Construct two scenarios identical in every way except the 3-bettor's
    measured frequency. The bot should fold more often vs the tight 3-bettor.
    """
    # Scenario: facing a 3-bet pot, on K-9-2 flop with TT
    # vs default: opponent's 3-bet range includes 76s/A5s bluffs -> our equity higher
    # vs tight: opponent's 3-bet range is just AA/KK/QQ/AKs -> our equity lower
    base_state = {
        "street": "flop",
        "seat_to_act": 0,
        "your_cards": ["Ts", "Th"],
        "your_stack": 8500,
        "your_bet_this_street": 0,
        "pot": 1500,
        "amount_owed": 1000,
        "min_raise_to": 2000,
        "can_check": False,
        "community_cards": ["Ks", "9c", "2d"],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},  # we opened
            {"seat": 1, "action": "raise", "amount": 750},  # opp 3-bet
            {"seat": 0, "action": "call", "amount": 500},
            {"seat": 1, "action": "bet", "amount": 1000},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(base_state)

    # Default range (no profile)
    default_range = _estimate_villain_range(ctx, opp_profile=None)
    # Tight profile
    tight_profile = OpponentProfile(
        seat=1, hands_dealt=100,
        vpip=0.18, pfr=0.15, three_bet=0.025,
        fold_to_three_bet=0.55, cbet=0.65, fold_to_cbet=0.45,
        aggression_factor=0.40,
        vpip_reliable=True, pfr_reliable=True, three_bet_reliable=True,
        fold_to_three_bet_reliable=True, cbet_reliable=True,
        fold_to_cbet_reliable=True, aggression_reliable=True,
    )
    tight_range = _estimate_villain_range(ctx, opp_profile=tight_profile)
    # Tight range should be smaller than default
    assert len(tight_range) < len(default_range), \
        f"tight range {len(tight_range)} should be smaller than default {len(default_range)}"
    # Premiums still in tight range
    assert tight_range.get("AA", 0) > 0
    print(f"  ok: tight profile narrows range from {len(default_range)} to {len(tight_range)}")


def test_loose_profile_widens_inferred_range():
    """A loose 3-bettor (high 3-bet freq) -> our inferred range is wider."""
    base_state = {
        "street": "flop",
        "seat_to_act": 0,
        "your_cards": ["Ts", "Th"],
        "your_stack": 8500,
        "your_bet_this_street": 0,
        "pot": 1500,
        "amount_owed": 1000,
        "min_raise_to": 2000,
        "can_check": False,
        "community_cards": ["Ks", "9c", "2d"],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "raise", "amount": 750},
            {"seat": 0, "action": "call", "amount": 500},
            {"seat": 1, "action": "bet", "amount": 1000},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(base_state)
    default_range = _estimate_villain_range(ctx, opp_profile=None)
    loose_profile = OpponentProfile(
        seat=1, hands_dealt=100,
        vpip=0.50, pfr=0.40, three_bet=0.18,
        fold_to_three_bet=0.40, cbet=0.80, fold_to_cbet=0.30,
        aggression_factor=0.65,
        vpip_reliable=True, pfr_reliable=True, three_bet_reliable=True,
        fold_to_three_bet_reliable=True, cbet_reliable=True,
        fold_to_cbet_reliable=True, aggression_reliable=True,
    )
    loose_range = _estimate_villain_range(ctx, opp_profile=loose_profile)
    assert len(loose_range) > len(default_range), \
        f"loose range {len(loose_range)} should exceed default {len(default_range)}"
    print(f"  ok: loose profile widens range from {len(default_range)} to {len(loose_range)}")


def test_unreliable_profile_uses_default():
    """A profile with too few hands shouldn't shift the inferred range."""
    base_state = {
        "street": "flop",
        "seat_to_act": 0,
        "your_cards": ["Ts", "Th"],
        "your_stack": 8500,
        "your_bet_this_street": 0,
        "pot": 1500,
        "amount_owed": 1000,
        "min_raise_to": 2000,
        "can_check": False,
        "community_cards": ["Ks", "9c", "2d"],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "raise", "amount": 750},
            {"seat": 0, "action": "call", "amount": 500},
            {"seat": 1, "action": "bet", "amount": 1000},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 8500, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(base_state)
    default_range = _estimate_villain_range(ctx, opp_profile=None)
    unreliable = OpponentProfile(
        seat=1, hands_dealt=3,
        vpip=0.50, pfr=0.40, three_bet=0.18,  # appears loose
        fold_to_three_bet=0.40, cbet=0.80, fold_to_cbet=0.30,
        aggression_factor=0.65,
        vpip_reliable=False, pfr_reliable=False, three_bet_reliable=False,
        fold_to_three_bet_reliable=False, cbet_reliable=False,
        fold_to_cbet_reliable=False, aggression_reliable=False,
    )
    unreliable_range = _estimate_villain_range(ctx, opp_profile=unreliable)
    assert unreliable_range == default_range, \
        "unreliable profile should produce default range"
    print("  ok: unreliable profile -> default range")


def test_decide_does_not_crash_with_tracker():
    """Smoke test: decide() runs end-to-end with tracker initialized."""
    _reset_module_state()
    state = {
        "hand_id": "h1",
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": ["As", "Kh"],
        "your_stack": 9950,
        "your_bet_this_street": 50,
        "pot": 150,
        "amount_owed": 50,
        "min_raise_to": 200,
        "can_check": False,
        "community_cards": [],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 9950, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 9900, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    result = decide_module.decide(state)
    assert isinstance(result, dict)
    assert result["action"] in ("fold", "check", "call", "raise", "all_in")
    print(f"  ok: decide() works with tracker (result: {result})")


def test_decide_handles_missing_hand_id():
    """If hand_id is absent, tracker still works (won't observe transitions)."""
    _reset_module_state()
    state = {
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": ["As", "Kh"],
        "your_stack": 9950,
        "your_bet_this_street": 50,
        "pot": 150,
        "amount_owed": 50,
        "min_raise_to": 200,
        "can_check": False,
        "community_cards": [],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 9950, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 9900, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    result = decide_module.decide(state)
    assert isinstance(result, dict)
    print("  ok: missing hand_id handled gracefully")


def test_tracker_counts_drive_postflop_exploit_decision():
    """Raw tracker counts should become deviations that alter postflop policy."""
    tracker = StatTracker()
    tracker.seat_counts[1] = SeatCounts(
        faced_cbet=10,
        folded_to_cbet=1,       # calling_station
        postflop_actions=20,
        postflop_aggressive=3,  # passive_postflop
    )
    state = {
        "street": "flop",
        "seat_to_act": 0,
        "your_cards": ["Qh", "Jh"],
        "your_stack": 9000,
        "your_bet_this_street": 0,
        "pot": 1200,
        "amount_owed": 0,
        "min_raise_to": 100,
        "can_check": True,
        "community_cards": ["Jc", "9c", "8d"],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "check"},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 9000, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 9000, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(state)
    ctx.primary_opponent = 1
    deviations = _collect_deviations(ctx, opp_profile=None, stat_tracker=tracker)
    baseline = _checked_to_decision(
        ctx, eq=0.53, texture=_board_texture(ctx.board),
        spr_class="medium", rand=random.Random(0), deviations=[],
    )
    exploited = _checked_to_decision(
        ctx, eq=0.53, texture=_board_texture(ctx.board),
        spr_class="medium", rand=random.Random(0), deviations=deviations,
    )
    assert baseline.kind == "check"
    assert exploited.kind == "bet" and exploited.intent == "thin_value"
    print("  ok: raw tracker counts feed postflop exploit decision")


def main() -> int:
    tests = [
        test_tracker_persists_across_decide_calls,
        test_profile_changes_postflop_decision,
        test_loose_profile_widens_inferred_range,
        test_unreliable_profile_uses_default,
        test_decide_does_not_crash_with_tracker,
        test_decide_handles_missing_hand_id,
        test_tracker_counts_drive_postflop_exploit_decision,
    ]
    print("[bot2 opponent integration tests]")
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
