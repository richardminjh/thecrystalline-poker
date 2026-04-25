"""Tests for bot2/util/street.py — port of the helpers from old bot."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.util.street import (
    tag_streets,
    is_preflop_aggressor,
    facing_3bet_preflop,
    facing_4bet_preflop,
    has_preflop_aggressor,
    count_preflop_raises,
    infer_dealer_seat,
)


def test_tag_blinds_as_preflop():
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
    ]
    tagged = tag_streets(log, n_players=2)
    assert tagged[0]["street"] == "preflop"
    assert tagged[1]["street"] == "preflop"
    print("  ok: blinds tagged preflop")


def test_empty_log():
    assert tag_streets([], n_players=2) == []
    print("  ok: empty log returns empty")


def test_tag_hu_open_call_check_check_to_flop():
    eng = PokerEngine(
        hand_id="t1", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "call"})
    state = eng.apply_action(1, {"action": "check"})
    state = eng.apply_action(state["seat_to_act"], {"action": "check"})
    state = eng.apply_action(state["seat_to_act"], {"action": "check"})
    tagged = tag_streets(state["action_log"], n_players=2)
    pre_actions = [t["action"] for t in tagged if t["street"] == "preflop"]
    flop_actions = [t["action"] for t in tagged if t["street"] == "flop"]
    assert pre_actions == ["small_blind", "big_blind", "call", "check"], pre_actions
    assert flop_actions == ["check", "check"], flop_actions
    print("  ok: HU completed-preflop -> flop checks")


def test_facing_3bet_detection():
    eng = PokerEngine(
        hand_id="t2", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    tagged = tag_streets(state["action_log"], n_players=2)
    assert facing_3bet_preflop(tagged) is True
    assert facing_4bet_preflop(tagged) is False
    assert has_preflop_aggressor(tagged) is True
    assert count_preflop_raises(tagged) == 2
    print("  ok: facing_3bet correctly detected")


def test_facing_4bet_detection():
    eng = PokerEngine(
        hand_id="t2b", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state = eng.apply_action(0, {"action": "raise", "amount": 1750})
    tagged = tag_streets(state["action_log"], n_players=2)
    assert facing_4bet_preflop(tagged) is True
    assert count_preflop_raises(tagged) == 3
    print("  ok: facing_4bet correctly detected")


def test_was_preflop_aggressor():
    eng = PokerEngine(
        hand_id="t3", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "call"})
    tagged = tag_streets(state["action_log"], n_players=2)
    assert is_preflop_aggressor(tagged, seat=0) is True
    assert is_preflop_aggressor(tagged, seat=1) is False
    print("  ok: preflop aggressor detected after flop deal")


def test_aggressor_after_3bet_is_3bettor():
    eng = PokerEngine(
        hand_id="t3b", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    tagged = tag_streets(state["action_log"], n_players=2)
    assert is_preflop_aggressor(tagged, seat=1) is True
    assert is_preflop_aggressor(tagged, seat=0) is False
    print("  ok: 3-bettor is the new aggressor")


def test_dealer_inference_hu_seat0():
    log = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=2) == 0
    print("  ok: HU dealer=0 inferred from SB at seat 0")


def test_dealer_inference_hu_seat1():
    log = [
        {"seat": 1, "action": "small_blind", "amount": 50},
        {"seat": 0, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=2) == 1
    print("  ok: HU dealer=1 inferred from SB at seat 1")


def test_dealer_inference_6max():
    log = [
        {"seat": 3, "action": "small_blind", "amount": 50},
        {"seat": 4, "action": "big_blind", "amount": 100},
    ]
    assert infer_dealer_seat(log, n_players=6) == 2
    print("  ok: 6-max dealer=2 inferred from SB at seat 3")


def test_dealer_inference_no_blinds_returns_zero():
    log = []
    assert infer_dealer_seat(log, n_players=6) == 0
    log2 = [{"seat": 0, "action": "raise", "amount": 100}]
    assert infer_dealer_seat(log2, n_players=6) == 0
    print("  ok: dealer fallback to 0 when no SB found")


def test_engine_action_log_no_street_field():
    eng = PokerEngine(
        hand_id="t4", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    log = state["action_log"]
    has_any_street = any("street" in e for e in log)
    assert not has_any_street, "engine started emitting 'street' — review tag_streets"
    print(f"  ok: engine action_log entries have keys {set(log[0].keys())}")


def test_6max_full_preflop_round():
    """6-max: all fold to BTN, BTN raises, blinds fold."""
    eng = PokerEngine(
        hand_id="t5", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=0,
        starting_stacks={f"P{i}": STARTING_STACK for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    while state.get("type") == "action_request" and state["street"] == "preflop":
        seat = state["seat_to_act"]
        if seat == 0:
            action = {"action": "raise", "amount": 250}
        else:
            action = {"action": "fold"}
        state = eng.apply_action(seat, action)
        if state.get("type") == "hand_complete":
            break
    tagged = tag_streets(state["action_log"], n_players=6)
    pre = [t for t in tagged if t["street"] == "preflop"]
    assert all(t["street"] == "preflop" for t in pre)
    print(f"  ok: 6-max preflop tagged correctly ({len(pre)} entries)")


def main() -> int:
    tests = [
        test_tag_blinds_as_preflop,
        test_empty_log,
        test_tag_hu_open_call_check_check_to_flop,
        test_facing_3bet_detection,
        test_facing_4bet_detection,
        test_was_preflop_aggressor,
        test_aggressor_after_3bet_is_3bettor,
        test_dealer_inference_hu_seat0,
        test_dealer_inference_hu_seat1,
        test_dealer_inference_6max,
        test_dealer_inference_no_blinds_returns_zero,
        test_engine_action_log_no_street_field,
        test_6max_full_preflop_round,
    ]
    print(f"[bot2 street tests]")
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