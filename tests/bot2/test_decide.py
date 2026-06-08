"""Integration tests for bot2/decide.py — the entry point.

These verify decide() returns valid action dicts for various engine states.
End-to-end smoke testing.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.context import HandContext
from bot2.decide import decide, _decision_to_action
from bot2.decision import Decision

VALID_ACTIONS = {"fold", "check", "call", "raise", "all_in"}


def test_returns_valid_dict_on_initial_state():
    eng = PokerEngine(
        hand_id="t1", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    result = decide(state)
    assert isinstance(result, dict)
    assert result["action"] in VALID_ACTIONS
    print(f"  ok: initial state -> {result}")


def test_returns_valid_dict_on_garbage_state():
    """Defensive: doesn't crash on completely empty/invalid state."""
    for bad in [{}, None, {"junk": True}, {"street": "preflop"}]:
        result = decide(bad)
        assert isinstance(result, dict)
        assert "action" in result
        assert result["action"] in VALID_ACTIONS
    print("  ok: garbage states return valid actions")


def test_returns_valid_dict_on_postflop():
    eng = PokerEngine(
        hand_id="t2", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "call"})  # SB completes
    state = eng.apply_action(1, {"action": "check"})  # BB checks
    # Now flop, BB to act
    result = decide(state)
    assert result["action"] in VALID_ACTIONS
    print(f"  ok: postflop state -> {result}")


def test_raise_amounts_legal():
    """If decide() returns a raise, the amount must be >= min_raise_to."""
    eng = PokerEngine(
        hand_id="t3", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state["your_cards"] = ["As", "Ah"]  # force AA
    result = decide(state)
    if result["action"] == "raise":
        assert "amount" in result
        assert result["amount"] >= state["min_raise_to"], \
            f"raise {result['amount']} < min_raise_to {state['min_raise_to']}"
    print(f"  ok: AA -> {result} (amount valid)")


def test_full_hand_no_crash():
    """Drive a full hand through bot2 vs a fold-everything opponent."""
    eng = PokerEngine(
        hand_id="t4", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    steps = 0
    while state.get("type") == "action_request" and steps < 50:
        seat = state["seat_to_act"]
        if seat == 0:
            action = decide(state)
        else:
            # Opponent always folds
            if state.get("can_check"):
                action = {"action": "check"}
            else:
                action = {"action": "fold"}
        state = eng.apply_action(seat, action)
        steps += 1
    assert state.get("type") == "hand_complete"
    print(f"  ok: full hand completed in {steps} steps")


def test_latency_under_budget():
    """decide() should average well under 200ms."""
    eng = PokerEngine(
        hand_id="t5", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "call"})
    # Now on flop — most expensive decision (postflop equity calc)
    durations = []
    for _ in range(50):
        t0 = time.perf_counter()
        decide(state)
        durations.append((time.perf_counter() - t0) * 1000)
    durations.sort()
    p99 = durations[int(len(durations) * 0.99)]
    avg = sum(durations) / len(durations)
    assert p99 < 200, f"p99 latency {p99:.2f}ms > 200ms budget"
    print(f"  ok: postflop decide latency avg={avg:.2f}ms p99={p99:.2f}ms")


def test_77_vs_template_3bet_does_not_call():
    """The trace example, end-to-end. We open 77, get 3-bet — should fold."""
    eng = PokerEngine(
        hand_id="trace", bot_ids=["bot2", "Template"], dealer_seat=0,
        starting_stacks={"bot2": STARTING_STACK, "Template": STARTING_STACK}, seed=169,
    )
    state = eng.start_hand()
    # Force the bot's hole cards to 77
    state["your_cards"] = ["7h", "7c"]
    # We open
    open_action = decide(state)
    assert open_action["action"] == "raise", f"77 should open, got {open_action}"
    state = eng.apply_action(0, open_action)
    # Template 3-bets (forcing it to mimic the trace)
    state = eng.apply_action(1, {"action": "raise", "amount": 1050})
    # Now we're facing 3-bet with 77
    state["your_cards"] = ["7h", "7c"]  # restore (state may have been rebuilt)
    response = decide(state)
    assert response["action"] == "fold", f"77 vs 3-bet should fold, got {response}"
    print(f"  ok: trace example — 77 opens, faces 3-bet, FOLDS instead of calling")


def test_aa_vs_3bet_does_not_fold():
    """AA facing a 3-bet should not fold — should 4-bet or call."""
    eng = PokerEngine(
        hand_id="t6", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state["your_cards"] = ["As", "Ah"]
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state["your_cards"] = ["As", "Ah"]
    response = decide(state)
    assert response["action"] in ("raise", "call", "all_in"), \
        f"AA vs 3-bet should not fold, got {response}"
    print(f"  ok: AA vs 3-bet -> {response}")


def test_min_raise_snapping():
    """A raise below min_raise_to should be snapped up."""
    # This is implicitly tested by the engine's _validate, but we should not
    # produce an under-raise in the first place. Just smoke-test that decide
    # doesn't crash on weird ranges.
    state = {
        "street": "preflop", "seat_to_act": 0,
        "your_cards": ["As", "Ah"],
        "your_stack": 9950, "your_bet_this_street": 50,
        "pot": 150, "amount_owed": 50,
        "min_raise_to": 200, "can_check": False,
        "community_cards": [], "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "A", "stack": 9950, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "B", "stack": 9900, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    result = decide(state)
    assert result["action"] in VALID_ACTIONS
    if result["action"] == "raise":
        assert result["amount"] >= state["min_raise_to"]
    print(f"  ok: min raise snapping works -> {result}")


def test_illegal_check_conversion_folds_instead_of_calls():
    """If policy asks to check while facing a bet, do not auto-call."""
    state = {
        "street": "turn", "seat_to_act": 0,
        "your_cards": ["8c", "2s"],
        "your_stack": 8000, "your_bet_this_street": 0,
        "pot": 4500, "amount_owed": 2000,
        "current_bet": 2000, "min_raise_to": 4000, "can_check": False,
        "community_cards": ["3h", "8s", "4d", "5c"],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "call", "amount": 50},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 1, "action": "raise", "amount": 2000},
        ],
        "players": [
            {"seat": 0, "bot_id": "A", "stack": 8000, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "B", "stack": 8000, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(state)
    result = _decision_to_action(Decision(kind="check", intent="safety"), ctx)
    assert result == {"action": "fold"}
    print("  ok: illegal check conversion -> fold")


def main() -> int:
    tests = [
        test_returns_valid_dict_on_initial_state,
        test_returns_valid_dict_on_garbage_state,
        test_returns_valid_dict_on_postflop,
        test_raise_amounts_legal,
        test_full_hand_no_crash,
        test_latency_under_budget,
        test_77_vs_template_3bet_does_not_call,
        test_aa_vs_3bet_does_not_fold,
        test_min_raise_snapping,
        test_illegal_check_conversion_folds_instead_of_calls,
    ]
    print("[bot2 decide tests]")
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
