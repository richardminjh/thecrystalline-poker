"""Tests for the multi-street commitment cap in postflop.py.

The cap should:
- Fire on turn/river when facing aggression with marginal pairs (committed > 30%)
- Fire on turn/river with weak equity (committed > 35%)
- NOT fire on flop (too early)
- NOT fire when can_check (no commitment without a bet to face)
- NOT fire if we have a set (strong hand with marginal pair)
- Override raise/call decisions but not check decisions
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

from bot2.context import HandContext
from bot2.postflop import (
    postflop_action,
    _apply_commitment_cap,
    _hand_is_marginal_pair,
    _has_set,
)
from bot2.decision import Decision


def _build_ctx(
    *,
    street="turn",
    hole=("8s", "8h"),
    board=("Kc", "9d", "2h", "5c"),
    pot=4000,
    owed=2000,
    my_stack=4000,  # Started 10000, now 4000 -> 60% committed
    can_check=False,
    seat=0,
    n_players=2,
    primary_opponent=1,
):
    state = {
        "street": street,
        "seat_to_act": seat,
        "your_cards": list(hole),
        "your_stack": my_stack,
        "your_bet_this_street": 0,
        "pot": pot,
        "amount_owed": owed,
        "min_raise_to": max(owed * 2, 100),
        "can_check": can_check,
        "community_cards": list(board),
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": my_stack, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": my_stack, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }
    ctx = HandContext.from_state(state)
    if primary_opponent is not None:
        ctx.primary_opponent = primary_opponent
    return ctx


def test_marginal_pair_cap_fires_on_turn():
    """88 on K92-5 turn, committed 60% (4000 stack from 10k start), facing bet -> fold."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("Kc", "9d", "2h", "5c"),
        my_stack=4000,
    )
    proposed = Decision(kind="call", intent="value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.45)
    assert capped.kind == "fold"
    assert capped.intent == "cap_marginal_pair"
    print(f"  ok: 88 turn cap fires -> {capped.kind}")


def test_marginal_pair_cap_doesnt_fire_with_set():
    """88 on 89K turn — we have a set of 8s. Don't cap."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("8d", "9c", "Kh", "2s"),  # 8 on flop = set
        my_stack=4000,
    )
    proposed = Decision(kind="call", intent="value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.85)
    assert capped.kind == "call"
    print(f"  ok: 88 with set -> not capped")


def test_cap_doesnt_fire_on_flop():
    """Flop is too early to cap — give the hand room to develop."""
    ctx = _build_ctx(
        street="flop",
        board=("Kc", "9d", "2h"),
        hole=("8s", "8h"),
        my_stack=4000,  # 60% committed (preflop only would normally be <5%, but test stacks force this)
    )
    proposed = Decision(kind="call", intent="value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.45)
    assert capped.kind == "call"
    print(f"  ok: flop -> not capped")


def test_cap_doesnt_fire_when_can_check():
    """No commitment without a bet to face."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("Kc", "9d", "2h", "5c"),
        my_stack=4000,
        can_check=True,
        owed=0,
    )
    proposed = Decision(kind="check", intent="passive")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.45)
    assert capped.kind == "check"
    print(f"  ok: can_check -> not capped")


def test_cap_passes_through_strong_hand_high_eq():
    """AA on a low board with full stack -> no cap, even if equity check."""
    ctx = _build_ctx(
        hole=("As", "Ah"),
        board=("8d", "3h", "2c", "5s"),
        my_stack=4000,
    )
    proposed = Decision(kind="raise", size_frac=0.7, intent="value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.88)
    assert capped.kind == "raise"
    print(f"  ok: AA with high equity -> not capped")


def test_weak_hand_cap_fires_on_river():
    """A8o on K92T9 river, weak hand, committed 70% facing bet -> fold."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "8d"),
        board=("Kc", "9d", "2h", "Ts", "9s"),  # we have a pair of 9s on board... wait, no. Just A-high.
        my_stack=3000,  # 70% committed
    )
    proposed = Decision(kind="call", intent="thin_value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.30)
    assert capped.kind == "fold"
    assert capped.intent == "cap_weak_hand"
    print(f"  ok: weak hand on river cap fires -> {capped.kind}")


def test_cap_doesnt_fire_low_commitment():
    """Even with marginal pair, low commitment shouldn't cap."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("Kc", "9d", "2h", "5c"),
        my_stack=8500,  # only 15% committed
    )
    proposed = Decision(kind="call", intent="value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.45)
    assert capped.kind == "call"
    print(f"  ok: low commitment -> not capped")


def test_cap_overrides_raise_decisions():
    """Cap also overrides raises, not just calls."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("Kc", "9d", "2h", "5c"),
        my_stack=4000,
    )
    proposed = Decision(kind="raise", size_frac=0.7, intent="thin_value")
    capped = _apply_commitment_cap(proposed, ctx, eq=0.40)
    assert capped.kind == "fold"
    print(f"  ok: raise capped to fold")


# --- Helper function tests ----------------------------------------------

def test_hand_is_marginal_pair():
    ctx_88 = _build_ctx(hole=("8s", "8h"))
    assert _hand_is_marginal_pair(ctx_88) is True

    ctx_TT = _build_ctx(hole=("Ts", "Th"))
    assert _hand_is_marginal_pair(ctx_TT) is False  # TT not marginal

    ctx_AK = _build_ctx(hole=("As", "Kh"))
    assert _hand_is_marginal_pair(ctx_AK) is False
    print("  ok: marginal pair detection works")


def test_has_set():
    # 88 on K92 -> no set
    ctx = _build_ctx(hole=("8s", "8h"), board=("Kc", "9d", "2h"))
    assert _has_set(ctx) is False

    # 88 on 892 -> set
    ctx2 = _build_ctx(hole=("8s", "8h"), board=("8c", "9d", "2h"))
    assert _has_set(ctx2) is True

    # AK on K82 -> no set (AK not pair)
    ctx3 = _build_ctx(hole=("As", "Kh"), board=("Kc", "8d", "2h"))
    assert _has_set(ctx3) is False
    print("  ok: set detection works")


# --- End-to-end via postflop_action -----------------------------------

def test_e2e_marginal_pair_committed_folds():
    """Drive the full postflop_action with a capped scenario."""
    ctx = _build_ctx(
        hole=("8s", "8h"),
        board=("Kc", "9d", "2h", "5c"),
        my_stack=4000,
        owed=2000,
    )
    decision = postflop_action(ctx, rng=random.Random(0))
    # Should fold due to cap (88 with 60% committed facing turn bet)
    assert decision.kind == "fold", f"expected fold, got {decision.kind}"
    print(f"  ok: e2e marginal pair committed -> fold")


def main() -> int:
    tests = [
        test_marginal_pair_cap_fires_on_turn,
        test_marginal_pair_cap_doesnt_fire_with_set,
        test_cap_doesnt_fire_on_flop,
        test_cap_doesnt_fire_when_can_check,
        test_cap_passes_through_strong_hand_high_eq,
        test_weak_hand_cap_fires_on_river,
        test_cap_doesnt_fire_low_commitment,
        test_cap_overrides_raise_decisions,
        test_hand_is_marginal_pair,
        test_has_set,
        test_e2e_marginal_pair_committed_folds,
    ]
    print("[bot2 postflop cap tests]")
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
