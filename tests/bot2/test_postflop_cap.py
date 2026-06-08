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
    _apply_finals_flop_raise_war_cap,
    _apply_finals_turn_river_risk_cap,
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
    action_log=None,
    my_bet_this_street=0,
):
    if action_log is None:
        action_log = [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ]
    players = [
        {"seat": i, "bot_id": f"p{i}", "stack": my_stack, "is_folded": False, "is_all_in": False, "state": "active"}
        for i in range(n_players)
    ]
    players[seat]["bot_id"] = "us"
    if n_players > 1:
        players[1 if seat != 1 else 0]["bot_id"] = "opp"

    state = {
        "street": street,
        "seat_to_act": seat,
        "your_cards": list(hole),
        "your_stack": my_stack,
        "your_bet_this_street": my_bet_this_street,
        "pot": pot,
        "amount_owed": owed,
        "min_raise_to": max(owed * 2, 100),
        "can_check": can_check,
        "community_cards": list(board),
        "action_log": action_log,
        "players": players,
    }
    ctx = HandContext.from_state(state)
    if primary_opponent is not None:
        ctx.primary_opponent = primary_opponent
    return ctx


def _turn_raise_war_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "call", "amount": 50},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "check", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 900},
        {"seat": 0, "action": "raise", "amount": 2600},
        {"seat": 1, "action": "raise", "amount": 6200},
    ]


def _river_pressure_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "call", "amount": 50},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "check", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 700},
        {"seat": 0, "action": "call", "amount": 700},
        {"seat": 1, "action": "raise", "amount": 1800},
        {"seat": 0, "action": "call", "amount": 1800},
        {"seat": 1, "action": "raise", "amount": 5400},
    ]


def _three_bet_river_jam_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "raise", "amount": 250},
        {"seat": 1, "action": "raise", "amount": 900},
        {"seat": 0, "action": "call", "amount": 650},
        {"seat": 1, "action": "raise", "amount": 1200},
        {"seat": 0, "action": "call", "amount": 1200},
        {"seat": 1, "action": "raise", "amount": 2800},
        {"seat": 0, "action": "call", "amount": 2800},
        {"seat": 1, "action": "all_in", "amount": 11000},
    ]


def _multiway_river_jam_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 2, "action": "call", "amount": 100},
        {"seat": 0, "action": "call", "amount": 50},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "raise", "amount": 600},
        {"seat": 0, "action": "call", "amount": 600},
        {"seat": 1, "action": "call", "amount": 600},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "raise", "amount": 1900},
        {"seat": 0, "action": "call", "amount": 1900},
        {"seat": 1, "action": "call", "amount": 1900},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 2, "action": "all_in", "amount": 9500},
    ]


def _river_check_raise_jam_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "raise", "amount": 250},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "raise", "amount": 700},
        {"seat": 1, "action": "call", "amount": 700},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "raise", "amount": 1700},
        {"seat": 1, "action": "call", "amount": 1700},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "raise", "amount": 3600},
        {"seat": 1, "action": "all_in", "amount": 14000},
    ]


def _flop_top_pair_raise_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "call", "amount": 50},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 112},
        {"seat": 0, "action": "raise", "amount": 514},
    ]


def _connected_top_pair_turn_pressure_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "call", "amount": 50},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 112},
        {"seat": 0, "action": "raise", "amount": 514},
        {"seat": 1, "action": "call", "amount": 514},
        {"seat": 1, "action": "raise", "amount": 575},
        {"seat": 0, "action": "raise", "amount": 2638},
    ]


def _qt_second_pair_raise_war_log(*, include_four_bet=False, include_call=False):
    actions = [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "raise", "amount": 250},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 0, "action": "check", "amount": 0},
        {"seat": 1, "action": "raise", "amount": 375},
        {"seat": 0, "action": "call", "amount": 375},
        {"seat": 0, "action": "raise", "amount": 937},
        {"seat": 1, "action": "raise", "amount": 2905},
    ]
    if include_four_bet:
        actions.extend([
            {"seat": 0, "action": "raise", "amount": 6265},
            {"seat": 1, "action": "raise", "amount": 15643},
        ])
    if include_call:
        actions.append({"seat": 0, "action": "call", "amount": 9378})
    return actions


def _finals_cap(proposed, ctx, eq=0.55):
    return _apply_finals_turn_river_risk_cap(proposed, ctx, eq=eq, texture={})


def _flop_cap(proposed, ctx, eq=0.55, texture=None):
    return _apply_finals_flop_raise_war_cap(proposed, ctx, eq=eq, texture=texture or {})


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


def test_finals_q9_top_pair_weak_kicker_paired_turn_folds():
    """Q9 on JJ5Q facing a turn raise war is not a stack-off hand."""
    ctx = _build_ctx(
        street="turn",
        hole=("Qh", "9h"),
        board=("Js", "Jd", "5c", "Qd"),
        pot=7000,
        owed=3600,
        my_stack=3600,
        action_log=_turn_raise_war_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx)
    assert capped.kind == "fold"
    assert capped.intent in {"cap_finals_paired_board_pressure", "cap_finals_terminal_marginal_calloff"}
    print("  ok: Q9 top pair weak kicker on paired turn -> fold")


def test_finals_t9_top_pair_on_paired_turn_does_not_jam():
    """T9 on T88x facing a turn raise war should not continue raising."""
    ctx = _build_ctx(
        street="turn",
        hole=("9s", "Th"),
        board=("4c", "8h", "Ts", "8c"),
        pot=9000,
        owed=5000,
        my_stack=18000,
        action_log=_turn_raise_war_log(),
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.75, intent="value"), ctx)
    assert capped.kind == "fold"
    print("  ok: T9 top pair on paired turn raise war -> no jam")


def test_finals_82o_connected_top_pair_turn_raise_war_folds():
    """82o checked from BB can see a flop, but cannot stack off top pair weak kicker."""
    ctx = _build_ctx(
        street="turn",
        seat=1,
        hole=("8c", "2s"),
        board=("3h", "8s", "4d", "5c"),
        pot=4491,
        owed=2063,
        my_stack=8061,
        action_log=_connected_top_pair_turn_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.66, intent="commit"), ctx, eq=0.72)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_connected_top_pair_pressure"
    print("  ok: 82o connected-board top pair vs turn raise war -> fold")


def test_finals_connected_top_pair_small_lead_remains_allowed():
    """The cap is pressure-aware; it does not ban ordinary low-risk value/protection bets."""
    ctx = _build_ctx(
        street="turn",
        seat=1,
        hole=("8c", "2s"),
        board=("3h", "8s", "4d", "5c"),
        pot=1200,
        owed=0,
        my_stack=8500,
        can_check=True,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "call", "amount": 50},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 1, "action": "raise", "amount": 112},
            {"seat": 0, "action": "call", "amount": 112},
        ],
    )
    proposed = Decision(kind="bet", size_frac=0.45, intent="protection")
    capped = _finals_cap(proposed, ctx, eq=0.70)
    assert capped.kind == "bet"
    print("  ok: connected-board top pair checked-to lead remains allowed")


def test_finals_ace_top_pair_wheel_texture_not_auto_capped():
    """Ace-top-pair is not the same risk class as low top pair on 3-8-4-5."""
    ctx = _build_ctx(
        street="turn",
        seat=1,
        hole=("As", "6c"),
        board=("8c", "3d", "Ah", "4h"),
        pot=4491,
        owed=2063,
        my_stack=8061,
        action_log=_connected_top_pair_turn_pressure_log(),
    )
    proposed = Decision(kind="raise", size_frac=0.66, intent="value")
    capped = _finals_cap(proposed, ctx, eq=0.72)
    assert capped.kind == "raise"
    print("  ok: ace-top-pair on wheel texture is not auto-capped")


def test_finals_tptk_clean_connected_pressure_is_not_overcapped():
    """Top-pair top-kicker on a merely three-connected board survives non-terminal pressure."""
    ctx = _build_ctx(
        street="turn",
        hole=("As", "8d"),
        board=("3h", "8s", "4d", "5c"),
        pot=5000,
        owed=1800,
        my_stack=9000,
        action_log=_connected_top_pair_turn_pressure_log(),
    )
    proposed = Decision(kind="call", intent="value")
    capped = _finals_cap(proposed, ctx, eq=0.68)
    assert capped.kind == "call"
    print("  ok: connected-board TPTK is not broadly overcapped")


def test_finals_terminal_marginal_top_pair_folds_even_with_pot_odds():
    """A huge pot cannot make non-forced marginal top pair a mandatory all-in call."""
    ctx = _build_ctx(
        street="turn",
        seat=1,
        hole=("8c", "2s"),
        board=("3h", "8s", "4d", "5c"),
        pot=23091,
        owed=10609,
        my_stack=3034,
        action_log=_connected_top_pair_turn_pressure_log()
        + [
            {"seat": 1, "action": "raise", "amount": 5602},
            {"seat": 0, "action": "all_in", "amount": 16211},
        ],
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.72)
    assert capped.kind == "fold"
    assert capped.intent in {
        "cap_finals_terminal_marginal_calloff",
        "cap_finals_connected_top_pair_pressure",
    }
    print("  ok: terminal connected top pair call-off folds despite pot odds")


def test_finals_connected_weak_top_pair_call_path_folds():
    """The cap must also fold call decisions, not only raises/jams."""
    ctx = _build_ctx(
        street="turn",
        seat=1,
        hole=("8c", "2s"),
        board=("3h", "8s", "4d", "5c"),
        pot=4491,
        owed=2063,
        my_stack=8061,
        action_log=_connected_top_pair_turn_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.74)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_connected_top_pair_pressure"
    print("  ok: connected-board weak top pair call path -> fold")


def test_finals_tptk_on_paired_board_extreme_pressure_folds():
    """Top pair top kicker is not a river call-off after paired-board pressure."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Qh"),
        board=("Qc", "7d", "7s", "2h", "4c"),
        pot=9000,
        owed=7000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.68)
    assert capped.kind == "fold"
    assert capped.intent in {"cap_finals_terminal_marginal_calloff", "cap_finals_paired_board_pressure"}
    print("  ok: TPTK on paired board with terminal pressure -> fold")


def test_finals_ak_tptk_paired_board_terminal_pressure_folds():
    """AK top pair is still only one pair when villain jams a paired river."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Kh"),
        board=("Ac", "7d", "2s", "7h", "Qd"),
        pot=24000,
        owed=12000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.78)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_terminal_marginal_calloff"
    print("  ok: AK TPTK paired-board terminal call-off -> fold")


def test_finals_ajo_three_bet_pot_river_jam_folds():
    """AJo top pair in a 3-bet pot is dominated too often to call off river."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Jh"),
        board=("Ac", "9d", "4s", "2h", "7c"),
        pot=18000,
        owed=8000,
        my_stack=8000,
        action_log=_three_bet_river_jam_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.72)
    assert capped.kind == "fold"
    assert capped.intent in {"cap_finals_three_bet_dominated_ace", "cap_finals_terminal_marginal_calloff"}
    print("  ok: AJo TPGK in 3-bet river jam spot -> fold")


def test_finals_ak_three_bet_clean_ace_top_pair_remains_allowed():
    """The dominated-ace guard does not fold AK on an unpaired clean river."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Kh"),
        board=("Ac", "9d", "4s", "2h", "7c"),
        pot=18000,
        owed=8000,
        my_stack=8000,
        action_log=_three_bet_river_jam_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.72)
    assert capped.kind == "call"
    print("  ok: AK clean ace-top-pair in 3-bet pot is not dominated-ace capped")


def test_finals_multiway_top_pair_terminal_pressure_folds():
    """Multiway river all-ins need nutted value; AQ top pair is not enough."""
    ctx = _build_ctx(
        street="river",
        seat=0,
        n_players=3,
        primary_opponent=2,
        hole=("As", "Qh"),
        board=("Qc", "8d", "3s", "5h", "2c"),
        pot=21000,
        owed=9500,
        my_stack=9500,
        action_log=_multiway_river_jam_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.76)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_multiway_terminal_one_pair"
    print("  ok: multiway top pair terminal pressure -> fold")


def test_finals_qq_connected_turn_overbet_folds():
    """QQ overpair on a connected turn should not stack off to huge pressure."""
    ctx = _build_ctx(
        street="turn",
        hole=("Qs", "Qh"),
        board=("Jc", "8d", "4s", "Th"),
        pot=9000,
        owed=8000,
        my_stack=11000,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 0, "action": "raise", "amount": 600},
            {"seat": 1, "action": "call", "amount": 600},
            {"seat": 1, "action": "raise", "amount": 8000},
        ],
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.75, intent="commit"), ctx, eq=0.74)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_turn_connected_overpair"
    print("  ok: QQ overpair connected-turn huge pressure -> fold")


def test_finals_true_two_pair_four_straight_check_raise_jam_folds():
    """True two pair on a four-straight river is not a check-raise jam call."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Qh"),
        board=("Ac", "Qs", "Td", "Jc", "3h"),
        pot=19000,
        owed=10400,
        my_stack=10400,
        action_log=_river_check_raise_jam_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.76)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_four_straight_non_nut"
    print("  ok: true two pair facing four-straight river check-raise jam -> fold")


def test_finals_qt_second_pair_turn_raise_war_does_not_3bet():
    """QT second pair on A43Q should not 3-bet after villain raises our turn lead."""
    ctx = _build_ctx(
        street="turn",
        hole=("Tc", "Qh"),
        board=("4d", "3c", "Ac", "Qs"),
        pot=5092,
        owed=1968,
        my_stack=20396,
        my_bet_this_street=937,
        action_log=_qt_second_pair_raise_war_log(),
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.66, intent="value"), ctx, eq=0.74)
    assert capped.kind == "call"
    assert capped.intent == "cap_finals_turn_raise_war_marginal_showdown_call_only"
    print("  ok: QT second pair facing turn raise -> call only, no 3-bet")


def test_finals_qt_second_pair_turn_four_bet_folds():
    """QT second pair must fold after villain 4-bets the turn raise-war."""
    ctx = _build_ctx(
        street="turn",
        hole=("Tc", "Qh"),
        board=("4d", "3c", "Ac", "Qs"),
        pot=23158,
        owed=9378,
        my_stack=15068,
        my_bet_this_street=6265,
        action_log=_qt_second_pair_raise_war_log(include_four_bet=True),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.74)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_turn_raise_war_marginal_showdown"
    print("  ok: QT second pair facing turn 4-bet -> fold")


def test_finals_qt_second_pair_checked_to_river_after_raise_war_checks():
    """If a raise-war leaves QT second pair checked-to on river, do not shove."""
    ctx = _build_ctx(
        street="river",
        hole=("Tc", "Qh"),
        board=("4d", "3c", "Ac", "Qs", "8c"),
        pot=32536,
        owed=0,
        my_stack=5690,
        can_check=True,
        action_log=_qt_second_pair_raise_war_log(include_four_bet=True, include_call=True),
    )
    capped = _finals_cap(Decision(kind="bet", size_frac=0.66, intent="value"), ctx, eq=0.74)
    assert capped.kind == "check"
    assert capped.intent == "cap_finals_prior_street_showdown_checked_to"
    print("  ok: QT second pair checked-to river after raise-war -> check")


def test_finals_qt_second_pair_river_folds_large_pressure():
    """QT second pair on A-Q-x-x river should not call or jam into large pressure."""
    ctx = _build_ctx(
        street="river",
        hole=("Tc", "Qh"),
        board=("4d", "3c", "Ac", "Qs", "8c"),
        pot=18000,
        owed=9000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="thin_value"), ctx)
    assert capped.kind == "fold"
    assert capped.intent in {"cap_finals_marginal_showdown", "cap_finals_river_marginal_barrel"}
    print("  ok: QT second pair vs large river pressure -> fold")


def test_finals_t9_weak_top_pair_paired_board_large_nonterminal_pressure_folds():
    """T9 on T88x should fold to large paired-board pressure even if not all-in yet."""
    ctx = _build_ctx(
        street="turn",
        hole=("9s", "Th"),
        board=("4c", "8h", "Ts", "8c"),
        pot=32523,
        owed=12375,
        my_stack=18151,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 367},
            {"seat": 1, "action": "call", "amount": 267},
            {"seat": 1, "action": "raise", "amount": 517},
            {"seat": 0, "action": "call", "amount": 517},
            {"seat": 1, "action": "raise", "amount": 1199},
            {"seat": 0, "action": "raise", "amount": 4310},
            {"seat": 1, "action": "call", "amount": 3123},
            {"seat": 0, "action": "raise", "amount": 9165},
        ],
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.78)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_paired_board_pressure"
    print("  ok: T9 weak top pair paired board large pressure -> fold")


def test_finals_k3_weak_top_pair_turn_raise_pressure_call_only():
    """K3 top pair weak kicker on a normal board can call, but cannot 3-bet turn pressure."""
    ctx = _build_ctx(
        street="turn",
        hole=("3c", "Kc"),
        board=("9s", "Kd", "5h", "4c"),
        pot=6778,
        owed=2714,
        my_stack=18360,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 0, "action": "raise", "amount": 552},
            {"seat": 1, "action": "call", "amount": 552},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 0, "action": "raise", "amount": 1156},
            {"seat": 1, "action": "raise", "amount": 3870},
        ],
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.66, intent="value"), ctx, eq=0.73)
    assert capped.kind == "call"
    assert capped.intent == "cap_finals_turn_top_pair_weak_pressure_call_only"
    print("  ok: K3 weak top pair facing turn raise -> call only")


def test_finals_a3_board_assisted_two_pair_folds_large_river_barrel():
    """A3 on K-6-6-3-J is not a large river barrel call."""
    ctx = _build_ctx(
        street="river",
        hole=("Ad", "3d"),
        board=("6s", "3c", "Ks", "6d", "Jd"),
        pot=8600,
        owed=5160,
        my_stack=12366,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "raise", "amount": 372},
            {"seat": 0, "action": "call", "amount": 372},
            {"seat": 1, "action": "raise", "amount": 1048},
            {"seat": 0, "action": "call", "amount": 1048},
            {"seat": 1, "action": "raise", "amount": 5160},
        ],
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.74)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_river_marginal_barrel"
    print("  ok: board-assisted two pair folds large river barrel")


def test_finals_j8_second_pair_folds_large_river_barrel():
    """J8 second pair cannot call a half-pot river barrel after prior streets."""
    ctx = _build_ctx(
        street="river",
        hole=("8d", "Jd"),
        board=("4s", "Kc", "Jh", "6d", "Th"),
        pot=9000,
        owed=4500,
        my_stack=8092,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "raise", "amount": 450},
            {"seat": 0, "action": "call", "amount": 450},
            {"seat": 1, "action": "raise", "amount": 1500},
            {"seat": 0, "action": "call", "amount": 1500},
            {"seat": 1, "action": "raise", "amount": 4500},
        ],
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.70)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_river_marginal_barrel"
    print("  ok: second pair folds large river barrel")


def test_finals_tt_double_paired_board_river_folds():
    """TT on 77266 is board-assisted two pair, not a river call-off."""
    ctx = _build_ctx(
        street="river",
        hole=("Tc", "Ts"),
        board=("2d", "7s", "7c", "6h", "6d"),
        pot=19000,
        owed=5200,
        my_stack=5200,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.60)
    assert capped.kind == "fold"
    assert capped.intent in {"cap_finals_board_assisted_two_pair", "cap_finals_terminal_marginal_calloff"}
    print("  ok: TT on double-paired board river -> fold")


def test_finals_tt_paired_connected_turn_does_not_jam():
    """TT on 7899 facing turn pressure should not turn two-pair into a jam."""
    ctx = _build_ctx(
        street="turn",
        hole=("Th", "Ts"),
        board=("7s", "8c", "9c", "9h"),
        pot=6500,
        owed=3200,
        my_stack=3900,
        action_log=_turn_raise_war_log(),
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.75, intent="value"), ctx)
    assert capped.kind == "fold"
    print("  ok: TT on paired connected turn -> no jam")


def test_finals_straight_on_four_flush_board_folds_to_jam():
    """A straight without a flush on a four-flush board is not a stack-off hand."""
    ctx = _build_ctx(
        street="river",
        hole=("Kc", "Qd"),
        board=("Th", "9h", "Js", "5h", "6h"),
        pot=22000,
        owed=15000,
        my_stack=18000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="raise", size_frac=0.75, intent="value"), ctx, eq=0.70)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_four_flush"
    print("  ok: straight on four-flush board facing jam -> fold")


def test_finals_trips_on_super_connected_board_folds_to_jam():
    """Non-set trips on a super-connected board should not call off."""
    ctx = _build_ctx(
        street="river",
        hole=("8d", "2d"),
        board=("8h", "8c", "9s", "Ts", "Js"),
        pot=16000,
        owed=10000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.62)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_connected_trips"
    print("  ok: trips on super-connected board vs jam -> fold")


def test_finals_trips_on_super_connected_board_high_eq_still_folds():
    """Optimistic equity cannot override vulnerable trips facing large river pressure."""
    ctx = _build_ctx(
        street="river",
        hole=("8d", "2d"),
        board=("8h", "8c", "9s", "Ts", "Js"),
        pot=16000,
        owed=10000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    capped = _finals_cap(Decision(kind="call", intent="value"), ctx, eq=0.78)
    assert capped.kind == "fold"
    assert capped.intent == "cap_finals_connected_trips"
    print("  ok: vulnerable trips on super-connected board folds even with high equity")


def test_finals_flush_on_four_flush_board_remains_aggressive():
    """Actual flushes are still value hands on four-flush boards."""
    ctx = _build_ctx(
        street="river",
        hole=("Ah", "2d"),
        board=("Kh", "Qh", "7h", "3h", "2c"),
        pot=12000,
        owed=4000,
        my_stack=10000,
        action_log=_river_pressure_log(),
    )
    proposed = Decision(kind="raise", size_frac=0.45, intent="value")
    capped = _finals_cap(proposed, ctx, eq=0.86)
    assert capped.kind == "raise"
    print("  ok: flush on four-flush board remains aggressive")


def test_finals_full_house_plus_remains_uncapped():
    """Full house+ should ignore the finals risk cap."""
    ctx = _build_ctx(
        street="river",
        hole=("8d", "8s"),
        board=("8h", "Tc", "Td", "4h", "2h"),
        pot=18000,
        owed=9000,
        my_stack=12000,
        action_log=_river_pressure_log(),
    )
    proposed = Decision(kind="raise", size_frac=0.75, intent="value")
    capped = _finals_cap(proposed, ctx, eq=0.95)
    assert capped.kind == "raise"
    print("  ok: full house+ remains uncapped")


def test_finals_dry_board_strong_value_remains_uncapped():
    """AA on a dry turn facing normal pressure should keep value-raising."""
    ctx = _build_ctx(
        street="turn",
        hole=("As", "Ah"),
        board=("Kc", "7d", "2s", "5h"),
        pot=5000,
        owed=1800,
        my_stack=12000,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "check", "amount": 0},
            {"seat": 0, "action": "raise", "amount": 500},
            {"seat": 1, "action": "call", "amount": 500},
            {"seat": 1, "action": "raise", "amount": 1800},
        ],
    )
    proposed = Decision(kind="raise", size_frac=0.66, intent="value")
    capped = _finals_cap(proposed, ctx, eq=0.82)
    assert capped.kind == "raise"
    print("  ok: dry-board AA value remains uncapped")


def test_finals_flop_weak_top_pair_raise_war_remains_aggressive():
    """Flop caps were rejected by A/B because they suppress too many big wins."""
    ctx = _build_ctx(
        street="flop",
        seat=1,
        hole=("8c", "2s"),
        board=("3h", "8s", "4d"),
        pot=1266,
        owed=402,
        my_stack=8061,
        action_log=_flop_top_pair_raise_log(),
    )
    proposed = Decision(kind="raise", size_frac=0.75, intent="value")
    capped = _flop_cap(proposed, ctx, eq=0.64)
    assert capped.kind == "raise"
    print("  ok: flop weak top pair raise war remains aggressive")


def test_finals_flop_dry_aa_overpair_remains_aggressive():
    """Dry-board premium overpairs are still value hands on the flop."""
    ctx = _build_ctx(
        street="flop",
        hole=("As", "Ah"),
        board=("Kc", "7d", "2s"),
        pot=3200,
        owed=900,
        my_stack=12000,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "call", "amount": 150},
            {"seat": 1, "action": "raise", "amount": 500},
            {"seat": 0, "action": "raise", "amount": 900},
        ],
    )
    proposed = Decision(kind="raise", size_frac=0.66, intent="value")
    capped = _flop_cap(proposed, ctx, eq=0.84, texture={"wet": False, "monotone": False, "two_tone": False})
    assert capped.kind == "raise"
    print("  ok: dry flop AA overpair remains aggressive")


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
        test_finals_q9_top_pair_weak_kicker_paired_turn_folds,
        test_finals_t9_top_pair_on_paired_turn_does_not_jam,
        test_finals_82o_connected_top_pair_turn_raise_war_folds,
        test_finals_connected_top_pair_small_lead_remains_allowed,
        test_finals_ace_top_pair_wheel_texture_not_auto_capped,
        test_finals_tptk_clean_connected_pressure_is_not_overcapped,
        test_finals_terminal_marginal_top_pair_folds_even_with_pot_odds,
        test_finals_connected_weak_top_pair_call_path_folds,
        test_finals_tptk_on_paired_board_extreme_pressure_folds,
        test_finals_ak_tptk_paired_board_terminal_pressure_folds,
        test_finals_ajo_three_bet_pot_river_jam_folds,
        test_finals_ak_three_bet_clean_ace_top_pair_remains_allowed,
        test_finals_multiway_top_pair_terminal_pressure_folds,
        test_finals_qq_connected_turn_overbet_folds,
        test_finals_true_two_pair_four_straight_check_raise_jam_folds,
        test_finals_qt_second_pair_turn_raise_war_does_not_3bet,
        test_finals_qt_second_pair_turn_four_bet_folds,
        test_finals_qt_second_pair_checked_to_river_after_raise_war_checks,
        test_finals_qt_second_pair_river_folds_large_pressure,
        test_finals_t9_weak_top_pair_paired_board_large_nonterminal_pressure_folds,
        test_finals_k3_weak_top_pair_turn_raise_pressure_call_only,
        test_finals_a3_board_assisted_two_pair_folds_large_river_barrel,
        test_finals_j8_second_pair_folds_large_river_barrel,
        test_finals_tt_double_paired_board_river_folds,
        test_finals_tt_paired_connected_turn_does_not_jam,
        test_finals_straight_on_four_flush_board_folds_to_jam,
        test_finals_trips_on_super_connected_board_folds_to_jam,
        test_finals_trips_on_super_connected_board_high_eq_still_folds,
        test_finals_flush_on_four_flush_board_remains_aggressive,
        test_finals_full_house_plus_remains_uncapped,
        test_finals_dry_board_strong_value_remains_uncapped,
        test_finals_flop_weak_top_pair_raise_war_remains_aggressive,
        test_finals_flop_dry_aa_overpair_remains_aggressive,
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
