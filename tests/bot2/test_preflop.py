"""Tests for bot2/preflop.py — preflop policy."""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.context import HandContext
from bot2.preflop import preflop_action
from bot2.decision import Decision
from bot2.opponent.profile import OpponentProfile, ProfileTable


def _state_to_ctx(state: dict) -> HandContext:
    return HandContext.from_state(state)


def _start_hu_hand(my_seat=0, dealer_seat=0, my_stack=10000, opp_stack=10000, seed=42):
    """Helper: start a HU hand and return the state at first decision."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=dealer_seat,
        starting_stacks={"A": my_stack, "B": opp_stack}, seed=seed,
    )
    state = eng.start_hand()
    return eng, state


def _force_hole(eng, seat: int, hole: list[str]):
    """Forcibly set hole cards for a seat. Used to make tests deterministic
    around hand strength."""
    import eval7
    eng.players[seat].hole_cards = [eval7.Card(c) for c in hole]


def _profile(
    seat: int,
    *,
    vpip=0.20,
    pfr=0.12,
    three_bet=0.03,
    aggression=0.20,
    reliable=True,
) -> OpponentProfile:
    return OpponentProfile(
        seat=seat, hands_dealt=60,
        vpip=vpip, pfr=pfr, three_bet=three_bet,
        fold_to_three_bet=0.55, cbet=0.55, fold_to_cbet=0.50,
        aggression_factor=aggression,
        vpip_reliable=reliable, pfr_reliable=reliable,
        three_bet_reliable=reliable, fold_to_three_bet_reliable=False,
        cbet_reliable=False, fold_to_cbet_reliable=False,
        aggression_reliable=reliable,
    )


def _sixmax_co_state(hole: list[str], stack: int = 10000) -> dict:
    eng = PokerEngine(
        hand_id="t", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": stack for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(5, {"action": "fold"})  # UTG
    state = eng.apply_action(0, {"action": "fold"})  # MP
    state["your_cards"] = hole
    return state


def _hu_oversized_4bet_state(hole: list[str], hand_id: str = "h00052") -> dict:
    return {
        "hand_id": hand_id,
        "street": "preflop",
        "seat_to_act": 0,
        "your_cards": hole,
        "your_stack": 8200,
        "your_bet_this_street": 1800,
        "pot": 10850,
        "amount_owed": 7200,
        "current_bet": 9000,
        "min_raise_to": 16200,
        "can_check": False,
        "community_cards": [],
        "action_log": [
            {"seat": 1, "action": "small_blind", "amount": 50},
            {"seat": 0, "action": "big_blind", "amount": 100},
            {"seat": 1, "action": "raise", "amount": 600},
            {"seat": 0, "action": "raise", "amount": 1800},
            {"seat": 1, "action": "raise", "amount": 9000},
        ],
        "players": [
            {"seat": 0, "bot_id": "us", "stack": 8200, "is_folded": False, "is_all_in": False, "state": "active"},
            {"seat": 1, "bot_id": "opp", "stack": 1000, "is_folded": False, "is_all_in": False, "state": "active"},
        ],
    }


def test_aa_unopened_btn_opens():
    """AA on BTN (unopened) should always open-raise."""
    eng, state = _start_hu_hand()
    _force_hole(eng, 0, ["As", "Ah"])
    state = eng.start_hand.__self__._build_state(0) if hasattr(eng.start_hand, '__self__') else state
    # Simpler: just rebuild state with hand
    state["your_cards"] = ["As", "Ah"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "open_raise", f"AA should open, got {d.kind}"
    print(f"  ok: AA unopened -> {d.kind}")


def test_72o_unopened_folds():
    """72o (unopened, BTN/SB) should fold."""
    eng, state = _start_hu_hand()
    state["your_cards"] = ["7c", "2d"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"72o should fold, got {d.kind}"
    print(f"  ok: 72o unopened -> fold")


def test_facing_open_with_aa_three_bets():
    """AA facing an open should 3-bet."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})  # SB opens
    state["your_cards"] = ["As", "Ah"]  # BB has AA
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "three_bet", f"AA vs open should 3-bet, got {d.kind}"
    print(f"  ok: AA vs open -> 3-bet")


def test_facing_open_with_77_calls():
    """77 facing an open from CO/BTN should flat (set-mining)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})  # SB opens
    state["your_cards"] = ["7s", "7h"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "call", f"77 vs open should call, got {d.kind}"
    print(f"  ok: 77 vs open -> call")


def test_facing_3bet_with_77_folds():
    """THE TRACE EXAMPLE: 77 facing a 3-bet should FOLD (not call as old bot did)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})  # SB opens (us)
    state = eng.apply_action(1, {"action": "raise", "amount": 750})  # BB 3-bets
    state["your_cards"] = ["7s", "7h"]  # SB has 77, facing 3-bet
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"77 vs 3-bet should fold (the trace bug), got {d.kind}"
    print(f"  ok: 77 vs 3-bet -> FOLD (trace bug fixed)")


def test_facing_3bet_with_aa_4bets():
    """AA facing a 3-bet should 4-bet."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state["your_cards"] = ["As", "Ah"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "four_bet", f"AA vs 3-bet should 4-bet, got {d.kind}"
    print(f"  ok: AA vs 3-bet -> 4-bet")


def test_facing_3bet_with_aks_calls_instead_of_4bet_bluffing():
    """AKs should usually call normal 3-bets, not default to 4-bet/fold."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state["your_cards"] = ["As", "Ks"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "call", f"AKs vs normal 3-bet should call, got {d.kind}"
    print("  ok: AKs vs normal 3-bet -> call")


def test_facing_3bet_with_a5s_does_not_4bet_unknown():
    """A5s blocker bluff is disabled unless the 3-bettor is reliably loose."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state["your_cards"] = ["As", "5s"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"A5s vs unknown 3-bet should not 4-bet, got {d.kind}"
    print("  ok: A5s vs unknown 3-bet -> fold")


def test_facing_3bet_with_jj_calls():
    """JJ facing a 3-bet should call (in the call_3bet_range)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state["your_cards"] = ["Js", "Jh"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    # JJ is in call_3bet_range
    assert d.kind == "call", f"JJ vs 3-bet should call, got {d.kind}"
    print(f"  ok: JJ vs 3-bet -> call")


def test_oversized_3bet_with_jj_folds():
    """JJ is a normal 3-bet call, but not against stack-threatening pressure."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 3500})
    state["your_cards"] = ["Js", "Jh"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"JJ vs oversized 3-bet should fold, got {d.kind}"
    print("  ok: JJ vs oversized 3-bet -> fold")


def test_short_stack_aa_shoves():
    """At 12 BB AA should shove (push-fold mode)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 1200, "B": 1200}, seed=42,
    )
    state = eng.start_hand()
    state["your_cards"] = ["As", "Ah"]
    ctx = _state_to_ctx(state)
    assert ctx.eff_stack_bb < 15
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "shove", f"AA at 12bb should shove, got {d.kind}"
    print(f"  ok: AA at {ctx.eff_stack_bb}bb -> shove")


def test_short_stack_72o_folds():
    """At 12 BB 72o should fold (too weak even for push-fold)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 1200, "B": 1200}, seed=42,
    )
    state = eng.start_hand()
    state["your_cards"] = ["7c", "2d"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"72o at 12bb should fold, got {d.kind}"
    print(f"  ok: 72o at {ctx.eff_stack_bb}bb -> fold")


def test_facing_4bet_with_aa_calls_or_shoves():
    """Facing 4-bet with AA: call (or 5-bet shove). Either is valid; just not fold."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state = eng.apply_action(0, {"action": "raise", "amount": 1750})  # 4-bet
    state["your_cards"] = ["As", "Ah"]
    ctx = _state_to_ctx(state)
    assert ctx.facing_4bet or ctx.n_preflop_raises >= 3
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind in ("call", "five_bet_shove"), f"AA vs 4-bet should call/shove, got {d.kind}"
    print(f"  ok: AA vs 4-bet -> {d.kind}")


def test_facing_4bet_with_jj_folds():
    """JJ facing 4-bet: should fold (not in call_4bet_range)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 750})
    state = eng.apply_action(0, {"action": "raise", "amount": 1750})
    state["your_cards"] = ["Js", "Jh"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"JJ vs 4-bet should fold, got {d.kind}"
    print(f"  ok: JJ vs 4-bet -> fold")


def test_oversized_4bet_with_ako_folds():
    """AKo is too high-variance to continue vs a stack-threatening 4-bet."""
    eng = PokerEngine(
        hand_id="t", bot_ids=["A", "B"], dealer_seat=0,
        starting_stacks={"A": 10000, "B": 10000}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(0, {"action": "raise", "amount": 250})
    state = eng.apply_action(1, {"action": "raise", "amount": 1200})
    state = eng.apply_action(0, {"action": "raise", "amount": 6000})
    state["your_cards"] = ["As", "Kh"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"AKo vs oversized 4-bet should fold, got {d.kind}"
    print("  ok: AKo vs oversized 4-bet -> fold")


def test_returns_decision_dataclass():
    """Smoke: every code path returns a Decision."""
    eng, state = _start_hu_hand()
    state["your_cards"] = ["As", "Ah"]
    ctx = _state_to_ctx(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert isinstance(d, Decision)
    print(f"  ok: returns Decision instance")


def test_frequency_mixing_eventually_takes_both_branches():
    """A hand at weight 0.5 should be raised about half the time, folded the other half."""
    # K2s is in BTN range at weight 0.5 in our encoding
    eng = PokerEngine(
        hand_id="t", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": 10000 for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    # Fold all to BTN. Need to actually walk: UTG=5, MP=0, CO=1, BTN=2
    # Fold UTG, MP, CO
    state = eng.apply_action(5, {"action": "fold"})
    state = eng.apply_action(0, {"action": "fold"})
    state = eng.apply_action(1, {"action": "fold"})
    # BTN to act
    state["your_cards"] = ["Ks", "2s"]  # K2s

    raises = 0
    folds = 0
    for trial in range(200):
        ctx = HandContext.from_state(state)
        d = preflop_action(ctx, rng=random.Random(trial))
        if d.kind == "open_raise":
            raises += 1
        elif d.kind == "fold":
            folds += 1
    # K2s is in BTN range at weight 0.5, so we expect roughly half-and-half
    # But also check: this isn't a hard lower bound, just sanity
    assert raises > 50 and folds > 50, f"K2s should mix: {raises} raises, {folds} folds"
    print(f"  ok: K2s frequency-mixes ({raises} raises, {folds} folds in 200 trials)")


def test_6max_utg_with_aa_opens():
    """6-max UTG with AA should always open."""
    eng = PokerEngine(
        hand_id="t", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": 10000 for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    # UTG = seat 5
    assert state["seat_to_act"] == 5
    state["your_cards"] = ["As", "Ah"]
    ctx = HandContext.from_state(state)
    assert ctx.position == "UTG"
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "open_raise", f"UTG AA should open, got {d.kind}"
    print(f"  ok: UTG AA -> open_raise")


def test_6max_utg_with_72o_folds():
    """6-max UTG with 72o should fold (not in UTG open range)."""
    eng = PokerEngine(
        hand_id="t", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": 10000 for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    state["your_cards"] = ["7c", "2d"]
    ctx = HandContext.from_state(state)
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"UTG 72o should fold, got {d.kind}"
    print(f"  ok: UTG 72o -> fold")


def test_co_steal_expands_vs_tight_passive_players():
    """K6s is outside baseline CO opens but should steal vs tight/passive field."""
    state = _sixmax_co_state(["Ks", "6s"])
    ctx = HandContext.from_state(state)
    assert ctx.position == "CO"
    profiles = {seat: _profile(seat) for seat in ctx.active_opponents}
    d = preflop_action(ctx, profile_table=ProfileTable(profiles), rng=random.Random(1))
    assert d.kind == "open_raise", f"CO K6s should steal vs passive players, got {d.kind}"
    print("  ok: CO steal expands vs tight/passive players")


def test_no_steal_expansion_vs_aggressive_profiles():
    """Aggressive remaining players should block the steal overlay."""
    state = _sixmax_co_state(["Ks", "6s"])
    ctx = HandContext.from_state(state)
    profiles = {
        seat: _profile(seat, vpip=0.48, pfr=0.34, three_bet=0.14, aggression=0.65)
        for seat in ctx.active_opponents
    }
    d = preflop_action(ctx, profile_table=ProfileTable(profiles), rng=random.Random(1))
    assert d.kind == "fold", f"CO K6s should not steal into aggressive players, got {d.kind}"
    print("  ok: aggressive profiles block steal expansion")


def test_no_steal_expansion_short_stack():
    """The steal overlay should not widen opens below 20bb."""
    state = _sixmax_co_state(["Ks", "6s"], stack=1900)
    ctx = HandContext.from_state(state)
    profiles = {seat: _profile(seat) for seat in ctx.active_opponents}
    d = preflop_action(ctx, profile_table=ProfileTable(profiles), rng=random.Random(0))
    assert d.kind == "fold", f"short-stack CO K6s should not use steal expansion, got {d.kind}"
    print("  ok: short stack blocks steal expansion")


def test_oversized_4bet_qq_folds_even_when_eff_stack_short():
    """Facing-4bet guard must run before short-stack push-fold."""
    ctx = HandContext.from_state(_hu_oversized_4bet_state(["Qh", "Qd"], hand_id="h00052"))
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"QQ vs oversized 4-bet should fold, got {d.kind}"
    print("  ok: QQ folds to oversized 4-bet despite short effective stack")


def test_oversized_4bet_ako_folds_even_when_eff_stack_short():
    ctx = HandContext.from_state(_hu_oversized_4bet_state(["Ad", "Kh"], hand_id="h00052"))
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"AKo vs oversized 4-bet should fold, got {d.kind}"
    print("  ok: AKo folds to oversized 4-bet despite short effective stack")


def test_early_game_kk_does_not_stack_off_to_huge_4bet():
    ctx = HandContext.from_state(_hu_oversized_4bet_state(["Ks", "Kh"], hand_id="h00012"))
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"early-game KK should not stack off, got {d.kind}"
    print("  ok: early-game KK avoids stack-off")


def test_early_game_aa_can_stack_off_to_huge_4bet():
    ctx = HandContext.from_state(_hu_oversized_4bet_state(["As", "Ah"], hand_id="h00012"))
    d = preflop_action(ctx, rng=random.Random(0))
    assert d.kind == "five_bet_shove", f"early-game AA should stack off, got {d.kind}"
    print("  ok: early-game AA can stack off")


def test_btn_steal_expands_to_k8o_vs_tight_passive_players():
    eng = PokerEngine(
        hand_id="t", bot_ids=[f"P{i}" for i in range(6)], dealer_seat=2,
        starting_stacks={f"P{i}": 10000 for i in range(6)}, seed=42,
    )
    state = eng.start_hand()
    state = eng.apply_action(5, {"action": "fold"})
    state = eng.apply_action(0, {"action": "fold"})
    state = eng.apply_action(1, {"action": "fold"})
    state["your_cards"] = ["Ks", "8d"]
    ctx = HandContext.from_state(state)
    assert ctx.position == "BTN"
    profiles = {seat: _profile(seat) for seat in ctx.active_opponents}
    d = preflop_action(ctx, profile_table=ProfileTable(profiles), rng=random.Random(1))
    assert d.kind == "open_raise", f"BTN K8o should steal vs passive players, got {d.kind}"
    print("  ok: BTN steal expands to K8o")


def main() -> int:
    tests = [
        test_aa_unopened_btn_opens,
        test_72o_unopened_folds,
        test_facing_open_with_aa_three_bets,
        test_facing_open_with_77_calls,
        test_facing_3bet_with_77_folds,
        test_facing_3bet_with_aa_4bets,
        test_facing_3bet_with_aks_calls_instead_of_4bet_bluffing,
        test_facing_3bet_with_a5s_does_not_4bet_unknown,
        test_facing_3bet_with_jj_calls,
        test_oversized_3bet_with_jj_folds,
        test_short_stack_aa_shoves,
        test_short_stack_72o_folds,
        test_facing_4bet_with_aa_calls_or_shoves,
        test_facing_4bet_with_jj_folds,
        test_oversized_4bet_with_ako_folds,
        test_returns_decision_dataclass,
        test_frequency_mixing_eventually_takes_both_branches,
        test_6max_utg_with_aa_opens,
        test_6max_utg_with_72o_folds,
        test_co_steal_expands_vs_tight_passive_players,
        test_no_steal_expansion_vs_aggressive_profiles,
        test_no_steal_expansion_short_stack,
        test_oversized_4bet_qq_folds_even_when_eff_stack_short,
        test_oversized_4bet_ako_folds_even_when_eff_stack_short,
        test_early_game_kk_does_not_stack_off_to_huge_4bet,
        test_early_game_aa_can_stack_off_to_huge_4bet,
        test_btn_steal_expands_to_k8o_vs_tight_passive_players,
    ]
    print("[bot2 preflop tests]")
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
