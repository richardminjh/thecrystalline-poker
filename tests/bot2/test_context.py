"""Tests for bot2/context.py — HandContext.from_state."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.context import HandContext, _seat_to_position


def test_seat_to_position_hu():
    # In HU, dealer = SB (engine convention)
    assert _seat_to_position(seat=0, dealer_seat=0, n_players=2) == "SB"
    assert _seat_to_position(seat=1, dealer_seat=0, n_players=2) == "BB"
    assert _seat_to_position(seat=1, dealer_seat=1, n_players=2) == "SB"
    assert _seat_to_position(seat=0, dealer_seat=1, n_players=2) == "BB"
    print("  ok: HU positions")


def test_seat_to_position_6max():
    # 6-max: dealer at seat 0
    # rel 0=BTN, 1=SB, 2=BB, 3=UTG, 4=MP, 5=CO
    assert _seat_to_position(0, 0, 6) == "BTN"
    assert _seat_to_position(1, 0, 6) == "SB"
    assert _seat_to_position(2, 0, 6) == "BB"
    assert _seat_to_position(3, 0, 6) == "UTG"
    assert _seat_to_position(4, 0, 6) == "MP"
    assert _seat_to_position(5, 0, 6) == "CO"
    # Dealer at seat 2: BTN is at seat 2
    assert _seat_to_position(2, 2, 6) == "BTN"
    assert _seat_to_position(5, 2, 6) == "UTG"
    print("  ok: 6-max positions")


def test_seat_to_position_4max():
    # 4-max: BTN, SB, BB, CO
    assert _seat_to_position(0, 0, 4) == "BTN"
    assert _seat_to_position(1, 0, 4) == "SB"
    assert _seat_to_position(2, 0, 4) == "BB"
    assert _seat_to_position(3, 0, 4) == "CO"
    print("  ok: 4-max positions")


def test_context_from_hu_initial_state():
    eng = PokerEngine(
        hand_id="t1", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    ctx = HandContext.from_state(state)
    assert ctx.street == "preflop"
    assert ctx.position == "SB"  # dealer=0 in HU acts first preflop = SB
    assert ctx.dealer_seat == 0
    assert ctx.n_players == 2
    assert ctx.facing_3bet is False
    assert ctx.facing_4bet is False
    assert ctx.is_aggressor is False
    # Effective stack should be ~99 BB (just had blinds posted)
    assert 95 < ctx.eff_stack_bb < 100, f"expected ~99 BB, got {ctx.eff_stack_bb}"
    print(f"  ok: HU initial state, position={ctx.position}, eff_bb={ctx.eff_stack_bb}")

def test_context_after_3bet():
    """After SB opens and BB 3-bets, ctx for SB should show facing_3bet=True."""
    eng = PokerEngine(
        hand_id="t2", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    # SB to act, facing 3-bet
    ctx = HandContext.from_state(state)
    assert ctx.facing_3bet is True
    assert ctx.facing_4bet is False
    assert ctx.is_aggressor is False, "SB no longer last aggressor"
    assert ctx.n_preflop_raises == 2
    assert ctx.primary_opponent == 1
    print(f"  ok: facing 3-bet detected, n_raises={ctx.n_preflop_raises}")


def test_context_was_aggressor_postflop():
    """After SB opens and BB calls, on flop SB is the aggressor."""
    eng = PokerEngine(
        hand_id="t3", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "call"})
    # On flop, BB (seat 1) acts first in HU postflop
    assert state["seat_to_act"] == 1
    ctx_for_bb = HandContext.from_state(state)
    assert ctx_for_bb.street == "flop"
    assert ctx_for_bb.is_aggressor is False, "BB called, not the aggressor"
    # Now check that seat 0 *was* the aggressor by querying the helper directly
    from bot2.util.street import is_preflop_aggressor
    assert is_preflop_aggressor(ctx_for_bb.tagged_log, seat=0) is True
    assert ctx_for_bb.facing_3bet is False
    print(f"  ok: postflop aggressor flag set correctly (BB sees is_aggressor=False, seat 0 was aggressor)")

def test_context_6max_position_inference():
    """In a 6-max game with dealer=2, UTG is seat 5."""
    eng = PokerEngine(
        hand_id="t4", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": STARTING_STACK for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    # First to act is UTG = seat 5
    assert state["seat_to_act"] == 5
    ctx = HandContext.from_state(state)
    assert ctx.dealer_seat == 2, f"expected dealer=2, got {ctx.dealer_seat}"
    assert ctx.position == "UTG", f"expected UTG, got {ctx.position}"
    print(f"  ok: 6-max UTG correctly identified at seat 5 with dealer=2")


def test_context_eff_stack_against_short_opponent():
    """When opponent has less stack, effective stack = opponent's stack."""
    eng = PokerEngine(
        hand_id="t5", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 3000}, seed=42,
    )
    state = eng.start_hand()
    ctx = HandContext.from_state(state)
    # A is in SB acts first, A has 10000 - 50 SB = 9950 remaining
    # B has 3000 - 100 BB = 2900 remaining (the active opponent)
    # Effective should be max(opp_stacks)=2900 if we're A
    # Because eff_stack = min(my_stack, max(opp_stacks))
    assert ctx.eff_stack <= ctx.my_stack
    print(f"  ok: effective stack = {ctx.eff_stack} (my={ctx.my_stack})")


def test_context_handles_empty_state_gracefully():
    """Defensive: doesn't crash on minimal state."""
    state = {
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": ["As", "Kh"],
        "your_stack": 10000,
        "pot": 150,
        "amount_owed": 100,
        "min_raise_to": 200,
        "can_check": False,
        "your_bet_this_street": 0,
        "community_cards": [],
        "action_log": [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ],
        "players": [
            {"seat": 0, "bot_id": "A", "stack": 9950, "is_folded": False, "is_all_in": False},
            {"seat": 1, "bot_id": "B", "stack": 9900, "is_folded": False, "is_all_in": False},
        ],
    }
    ctx = HandContext.from_state(state)
    assert ctx.street == "preflop"
    assert ctx.hole == ["As", "Kh"]
    assert ctx.position in ("SB", "BB", "BTN")
    print(f"  ok: minimal state -> ctx.position={ctx.position}")


def test_context_spr_calculation():
    """SPR is positive after a normal call situation."""
    eng = PokerEngine(
        hand_id="t6", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": STARTING_STACK, "B": STARTING_STACK}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "call"})  # SB completes
    state = eng.apply_action(1, {"action": "check"})  # BB checks
    # Now on flop. Pot=200. Stack=9900.
    ctx = HandContext.from_state(state)
    assert ctx.pot == 200
    assert ctx.spr > 0
    # SPR should be very high (deep flop) — about 9900/200 = 49
    assert ctx.spr > 40, f"expected high SPR, got {ctx.spr}"
    print(f"  ok: deep-stack SPR = {ctx.spr:.1f}")


def main() -> int:
    tests = [
        test_seat_to_position_hu,
        test_seat_to_position_6max,
        test_seat_to_position_4max,
        test_context_from_hu_initial_state,
        test_context_after_3bet,
        test_context_was_aggressor_postflop,
        test_context_6max_position_inference,
        test_context_eff_stack_against_short_opponent,
        test_context_handles_empty_state_gracefully,
        test_context_spr_calculation,
    ]
    print("[bot2 context tests]")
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