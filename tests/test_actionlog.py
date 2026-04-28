"""Regression tests for street-tagging the action_log.

The engine doesn't tag action_log entries with the street they happened on,
so we infer it by walking the log. These tests run real engine sequences
and check that the inferred tags are correct.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.util.street import (
    tag_streets,
    is_preflop_aggressor,
    facing_3bet_preflop,
    has_preflop_aggressor,
    count_preflop_raises,
    infer_dealer_seat,
)


def test_tag_blinds_as_preflop():
    """Just blinds in the log should both be tagged preflop."""
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
    ]
    tagged = tag_streets(log, n_players=2)
    assert tagged[0]["street"] == "preflop"
    assert tagged[1]["street"] == "preflop"
    print("  ok: blinds tagged preflop")


def test_tag_hu_open_call_check_check_to_flop():
    """HU: SB calls, BB checks, then a flop check-check. Streets transition correctly."""
    eng = PokerEngine(
        hand_id="t1",
        bot_ids=["A", "B"],
        dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK},
        seed=42,
    )
    state = eng.start_hand()
    # SB completes
    state = eng.apply_action(0, {"action": "call"})
    # BB checks
    state = eng.apply_action(1, {"action": "check"})
    # Now we should be on flop. Both check.
    state = eng.apply_action(state["seat_to_act"], {"action": "check"})
    state = eng.apply_action(state["seat_to_act"], {"action": "check"})
    # Inspect tagged log
    tagged = tag_streets(state["action_log"], n_players=2)
    streets = [t["street"] for t in tagged]
    actions = [t["action"] for t in tagged]
    print(f"  log: {list(zip(actions, streets))}")
    # Blinds + SB call + BB check should all be preflop
    pre = [t for t in tagged if t["street"] == "preflop"]
    pre_actions = [t["action"] for t in pre]
    assert pre_actions == ["small_blind", "big_blind", "call", "check"], pre_actions
    # Two flop checks
    flop = [t for t in tagged if t["street"] == "flop"]
    assert [t["action"] for t in flop] == ["check", "check"], [t["action"] for t in flop]
    print("  ok: HU completed-preflop -> flop checks")


def test_facing_3bet_detection():
    """SB opens, BB 3-bets — SB should detect facing_3bet=True."""
    eng = PokerEngine(
        hand_id="t2",
        bot_ids=["A", "B"],
        dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK},
        seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})  # SB opens
    state = eng.apply_action(1, {"action": "raise", "amount": 750})  # BB 3-bets
    # SB to act, facing 3-bet
    tagged = tag_streets(state["action_log"], n_players=2)
    assert facing_3bet_preflop(tagged) is True, [t for t in tagged]
    assert has_preflop_aggressor(tagged) is True
    assert count_preflop_raises(tagged) == 2
    print("  ok: facing_3bet correctly detected")


def test_was_preflop_aggressor():
    """SB opens, BB calls, on flop SB should know it was the preflop aggressor."""
    eng = PokerEngine(
        hand_id="t3",
        bot_ids=["A", "B"],
        dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK},
        seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})  # SB opens
    state = eng.apply_action(1, {"action": "call"})  # BB calls
    # On the flop now, BB to act first
    tagged = tag_streets(state["action_log"], n_players=2)
    assert is_preflop_aggressor(tagged, seat=0) is True, "SB was the aggressor"
    assert is_preflop_aggressor(tagged, seat=1) is False, "BB just called"
    print("  ok: preflop aggressor detected after flop deal")


def test_dealer_inference_hu_seat0():
    """HU dealer=0: SB poster is seat 0."""
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=2) == 0
    print("  ok: HU dealer=0 inferred from SB at seat 0")


def test_dealer_inference_hu_seat1():
    """HU dealer=1: SB poster is seat 1, dealer = SB seat in HU."""
    log = [
        {"seat": 1, "action": "small_blind", "amount": 50},
        {"seat": 0, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=2) == 1
    print("  ok: HU dealer=1 inferred from SB at seat 1")


def test_dealer_inference_6max():
    """6-max dealer=2: SB at seat 3, dealer = SB - 1 = seat 2."""
    log = [
        {"seat": 3, "action": "small_blind", "amount": 50},
        {"seat": 4, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=6) == 2
    print("  ok: 6-max dealer=2 inferred from SB at seat 3")


def test_engine_action_log_has_no_street_field():
    """Sanity: confirm the engine really doesn't emit a 'street' field
    on action_log entries. If this ever starts failing, we can remove
    tag_streets entirely."""
    eng = PokerEngine(
        hand_id="t4",
        bot_ids=["A", "B"],
        dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK},
        seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    log = state["action_log"]
    has_any_street = any("street" in e for e in log)
    assert not has_any_street, "Engine started emitting 'street'! Update bot2/util/street.py"
    print(f"  ok: engine action_log entries have keys {set(log[0].keys())}")


def main() -> int:
    failed = 0
    print("[actionlog regression]")
    for test in (
        test_tag_blinds_as_preflop,
        test_tag_hu_open_call_check_check_to_flop,
        test_facing_3bet_detection,
        test_was_preflop_aggressor,
        test_dealer_inference_hu_seat0,
        test_dealer_inference_hu_seat1,
        test_dealer_inference_6max,
        test_engine_action_log_has_no_street_field,
    ):
        try:
            test()
        except AssertionError as e:
            print(f"  FAIL: {test.__name__}: {e}")
            failed += 1
        except Exception as e:
            print(f"  ERROR: {test.__name__}: {type(e).__name__}: {e}")
            failed += 1
    print()
    if failed:
        print(f"{failed} TEST(S) FAILED")
        return 1
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
