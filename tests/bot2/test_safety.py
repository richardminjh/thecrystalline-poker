"""Tests for bot2/safety.py — the last-resort fallback."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.safety import safe_action


def test_none_state():
    assert safe_action(None) == {"action": "fold"}
    print("  ok: None -> fold")


def test_empty_state():
    assert safe_action({}) == {"action": "check"}
    print("  ok: empty -> check (owed=0 default)")


def test_can_check():
    state = {"can_check": True, "amount_owed": 0, "pot": 200}
    assert safe_action(state) == {"action": "check"}
    print("  ok: can_check -> check")


def test_zero_owed_no_check_flag():
    state = {"can_check": False, "amount_owed": 0, "pot": 200}
    assert safe_action(state) == {"action": "check"}
    print("  ok: owed=0 -> check even without can_check")


def test_cheap_call():
    # owed=50, pot=400 -> ratio 0.125 < 0.20 -> call
    state = {"can_check": False, "amount_owed": 50, "pot": 400}
    assert safe_action(state) == {"action": "call"}
    print("  ok: cheap call")


def test_expensive_call_folds():
    # owed=200, pot=400 -> ratio 0.5 > 0.20 -> fold
    state = {"can_check": False, "amount_owed": 200, "pot": 400}
    assert safe_action(state) == {"action": "fold"}
    print("  ok: expensive call -> fold")


def test_garbage_dict_doesnt_crash():
    state = {"junk": "data", "more_junk": [1, 2, 3]}
    result = safe_action(state)
    assert isinstance(result, dict)
    assert "action" in result
    print(f"  ok: garbage state -> {result}")


def test_partial_state():
    state = {"pot": 1000}  # missing owed, can_check
    result = safe_action(state)
    assert "action" in result
    print(f"  ok: partial state -> {result}")


def test_negative_values_dont_crash():
    state = {"can_check": False, "amount_owed": -5, "pot": -100}
    result = safe_action(state)
    assert "action" in result
    print(f"  ok: negative values -> {result}")


def test_returns_valid_actions_only():
    valid = {"fold", "check", "call", "raise", "all_in"}
    test_states = [None, {}, {"foo": "bar"}, {"can_check": True}, {"amount_owed": 99999, "pot": 1}]
    for s in test_states:
        result = safe_action(s)
        assert result["action"] in valid, f"got {result} for {s}"
    print("  ok: always returns valid action")


def main() -> int:
    tests = [
        test_none_state,
        test_empty_state,
        test_can_check,
        test_zero_owed_no_check_flag,
        test_cheap_call,
        test_expensive_call_folds,
        test_garbage_dict_doesnt_crash,
        test_partial_state,
        test_negative_values_dont_crash,
        test_returns_valid_actions_only,
    ]
    print("[bot2 safety tests]")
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