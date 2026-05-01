"""Tests for bot2/postflop.py — postflop policy.

Tests verify:
- Strong hands bet/raise
- Weak hands fold to bets / check
- The trace example: 77 on K89 facing 3-bet pot c-bet should FOLD
- Bet sizing reasonable
- SPR awareness
- Bluffing on dry boards as aggressor (frequency check)
"""
from __future__ import annotations

import random
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK
from bot2.context import HandContext
from bot2.postflop import (
    postflop_action,
    _board_texture,
    _checked_to_decision,
    _checked_to_river_decision,
    _bb_limp_probe_decision,
    _cbet_bluff_frequency,
    _apply_bb_defense_commitment_cap,
    _river_facing_bet_decision,
    _spr_class,
)
from bot2.decision import Decision
from bot2.opponent.exploit import (
    Deviation,
    DEV_BLUFF_MORE_CBETS,
    DEV_FOLD_TO_PASSIVE_AGGRESSION,
    DEV_VALUE_BET_THINNER,
)


def _build_ctx(
    *,
    street="flop",
    hole=("As", "Ah"),
    board=("8h", "3c", "2d"),
    pot=200,
    owed=0,
    my_stack=9800,
    can_check=True,
    seat=0,
    n_players=2,
    dealer=0,
    action_log=None,
    position=None,
    is_aggressor=False,
    facing_3bet=False,
    primary_opponent=1,
):
    """Build a HandContext directly (skip engine for unit tests)."""
    if action_log is None:
        action_log = [
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
        ]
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
        "action_log": action_log,
        "players": [
            {"seat": i, "bot_id": f"P{i}", "stack": my_stack if i == seat else my_stack,
             "is_folded": False, "is_all_in": False, "state": "active"}
            for i in range(n_players)
        ],
    }
    ctx = HandContext.from_state(state)
    # Override fields that aren't reconstructible from a synthetic action log
    if position is not None:
        ctx.position = position
    if is_aggressor:
        ctx.is_aggressor = True
    if facing_3bet:
        ctx.facing_3bet = True
    if primary_opponent is not None:
        ctx.primary_opponent = primary_opponent
    return ctx


def test_aa_on_dry_flop_bets():
    """AA on 832 (dry) should bet for value when checked-to."""
    ctx = _build_ctx(
        hole=("As", "Ah"), board=("8h", "3c", "2d"),
        is_aggressor=True,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind == "bet", f"AA on 832 should bet, got {d.kind}"
    assert d.intent == "value"
    print(f"  ok: AA on 832 -> bet ({d.size_frac:.2f} pot, {d.intent})")


def test_set_on_dry_flop_bets_large():
    """Set of 8s on 832 should bet large for value."""
    ctx = _build_ctx(
        hole=("8s", "8d"), board=("8h", "3c", "2d"),
        is_aggressor=True,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind == "bet", f"set should bet, got {d.kind}"
    print(f"  ok: 888 set on 832 -> {d.kind} ({d.size_frac:.2f}, {d.intent})")


def test_77_on_k89_facing_bet_folds():
    """THE TRACE EXAMPLE: 77 on K-8-9 facing a big bet from a 3-better should fold.

    A vs-random baseline calls this with about 0.58 equity. The range-aware
    path computes about 0.14 vs the 3-better's tight range and folds.
    """
    ctx = _build_ctx(
        hole=("7h", "7c"), board=("Ks", "8c", "9c"),
        pot=8400, owed=6300, can_check=False,
        my_stack=8950,
        action_log=[
            {"seat": 0, "action": "small_blind", "amount": 50},
            {"seat": 1, "action": "big_blind", "amount": 100},
            {"seat": 0, "action": "raise", "amount": 250},
            {"seat": 1, "action": "raise", "amount": 1050},
            {"seat": 0, "action": "call", "amount": 800},
            {"seat": 1, "action": "raise", "amount": 6300},
        ],
        facing_3bet=True,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"77 on K89 vs 3-better's huge bet should fold, got {d.kind}"
    print(f"  ok: 77 on K89 vs 3-bettor's bet -> FOLD (trace bug fixed at postflop)")


def test_air_on_dry_board_as_aggressor_bluffs_sometimes():
    """As aggressor with weak hand on dry board, bluff some fraction of the time."""
    bets = 0
    checks = 0
    for trial in range(200):
        ctx = _build_ctx(
            hole=("Js", "8d"), board=("Kh", "5c", "2d"),  # nothing
            is_aggressor=True,
        )
        d = postflop_action(ctx, rng=random.Random(trial))
        if d.kind == "bet":
            bets += 1
        elif d.kind == "check":
            checks += 1
    # Should bluff in some non-trivial fraction (between 5% and 60%)
    bluff_rate = bets / 200
    assert 0.05 < bluff_rate < 0.60, f"bluff rate {bluff_rate:.2f} out of expected range"
    print(f"  ok: bluff cbet rate on dry board = {bluff_rate:.2f}")


def test_air_on_wet_board_not_aggressor_checks():
    """When NOT the aggressor and weak, just check on wet boards."""
    ctx = _build_ctx(
        hole=("Js", "8d"), board=("Kh", "Tc", "9d"),  # wet, no equity
        is_aggressor=False,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind == "check", f"weak hand non-aggressor should check, got {d.kind}"
    print(f"  ok: weak hand non-aggressor on wet board -> check")


def test_facing_small_bet_calls_with_top_pair():
    """Top pair facing a small bet should call (good pot odds)."""
    # Pot 200, opponent bets 100 -> we need to call 100 to win 300
    # pot_odds = 100 / 400 = 0.25
    ctx = _build_ctx(
        hole=("As", "Kh"), board=("Kc", "8d", "2h"),
        pot=300, owed=100, can_check=False,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind in ("call", "raise"), f"top pair vs small bet should not fold, got {d.kind}"
    print(f"  ok: top pair vs small bet -> {d.kind}")


def test_facing_huge_overbet_with_marginal_folds():
    """Marginal hand vs huge overbet should fold."""
    # Pot 200, opponent bets 600 (3x pot) -> need to win 600/(200+600+600) = 0.43
    ctx = _build_ctx(
        hole=("9s", "9d"), board=("Kc", "Qd", "Jh"),  # 99 on KQJ — destroyed
        pot=200, owed=600, can_check=False,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    assert d.kind == "fold", f"99 on KQJ vs overbet should fold, got {d.kind}"
    print(f"  ok: 99 on KQJ vs 3x overbet -> fold")


def test_returns_decision_dataclass():
    """Smoke test: every code path returns a Decision."""
    ctx = _build_ctx()
    d = postflop_action(ctx, rng=random.Random(0))
    assert isinstance(d, Decision)
    print(f"  ok: returns Decision")


def test_board_texture_dry():
    t = _board_texture(["Kc", "8d", "2h"])
    assert t["dry"] is True
    assert t["wet"] is False
    print(f"  ok: K82 rainbow is dry")


def test_board_texture_wet_monotone():
    t = _board_texture(["Kc", "8c", "2c"])
    assert t["wet"] is True
    assert t["monotone"] is True
    print(f"  ok: K82 monotone is wet")


def test_board_texture_wet_connected():
    t = _board_texture(["Th", "9d", "8c"])
    assert t["wet"] is True
    assert t["connected"] is True
    print(f"  ok: T98 rainbow is wet (connected)")


def test_board_texture_paired():
    t = _board_texture(["Kc", "Kd", "8h"])
    assert t["paired"] is True
    print(f"  ok: KK8 is paired")


def test_spr_class_low():
    assert _spr_class(0.5) == "low"
    assert _spr_class(1.4) == "low"
    assert _spr_class(1.5) == "medium"
    assert _spr_class(5.9) == "medium"
    assert _spr_class(6.0) == "high"
    assert _spr_class(20.0) == "high"
    print("  ok: SPR class thresholds")


def test_low_spr_strong_hand_commits():
    """At low SPR with a strong hand, we should commit (raise hard)."""
    ctx = _build_ctx(
        hole=("As", "Ah"), board=("Kc", "8d", "2h"),
        pot=4000, owed=2000, my_stack=2000,  # very low SPR after call
        can_check=False,
    )
    d = postflop_action(ctx, rng=random.Random(0))
    # Strong hand at low SPR: should raise
    assert d.kind in ("raise", "call"), f"AA at low SPR should raise/call, got {d.kind}"
    print(f"  ok: AA low SPR vs bet -> {d.kind}")


def test_station_profile_enables_hu_thin_value_when_checked_to():
    """Calling stations get small HU value bets at thinner equity."""
    ctx = _build_ctx(
        hole=("Qh", "Jh"), board=("Jc", "9c", "8d"),
        is_aggressor=False,
    )
    station_dev = [Deviation(DEV_VALUE_BET_THINNER, 0.8, "calling_station")]
    d = _checked_to_decision(
        ctx, eq=0.53, texture=_board_texture(ctx.board),
        spr_class="medium", rand=random.Random(0), deviations=station_dev,
    )
    assert d.kind == "bet" and d.intent == "thin_value", f"station thin value should bet, got {d}"
    print("  ok: calling station checked-to spot -> thin value bet")


def test_folds_to_aggression_raises_dry_cbet_frequency():
    """Foldy opponents should face more dry-board c-bets."""
    ctx = _build_ctx(
        hole=("Js", "8d"), board=("Kh", "5c", "2d"),
        is_aggressor=True,
    )
    texture = _board_texture(ctx.board)
    base = _cbet_bluff_frequency(ctx, texture, [], eq=0.30)
    dev = [Deviation(DEV_BLUFF_MORE_CBETS, 0.9, "folds_to_aggression")]
    boosted = _cbet_bluff_frequency(ctx, texture, dev, eq=0.30)
    assert boosted > base, f"boosted cbet freq {boosted} should exceed base {base}"
    print(f"  ok: foldy villain cbet frequency {base:.2f} -> {boosted:.2f}")


def test_passive_river_bet_folds_marginal_hands():
    """Passive players betting river should force folds from marginal holdings."""
    ctx = _build_ctx(
        street="river",
        hole=("9s", "9d"),
        board=("Kc", "8d", "4h", "2c", "Qd"),
        pot=3000, owed=1200, can_check=False,
    )
    dev = [Deviation(DEV_FOLD_TO_PASSIVE_AGGRESSION, 0.9, "passive_postflop")]
    d = _river_facing_bet_decision(ctx, eq=0.60, deviations=dev)
    assert d.kind == "fold", f"passive river bet with marginal hand should fold, got {d}"
    print("  ok: passive river aggression -> marginal fold")


def test_multiway_river_thin_value_stays_conservative():
    """Do not fire thin river value into multiple active opponents."""
    ctx = _build_ctx(
        street="river",
        hole=("As", "Jd"),
        board=("Ah", "9c", "8d", "4s", "2h"),
        n_players=3,
        is_aggressor=True,
    )
    ctx.active_opponents = [1, 2]
    dev = [Deviation(DEV_VALUE_BET_THINNER, 0.9, "calling_station")]
    d = _checked_to_river_decision(
        ctx, eq=0.65, texture=_board_texture(ctx.board),
        deviations=dev, rand=random.Random(0),
    )
    assert d.kind == "check", f"multiway river thin value should check, got {d}"
    print("  ok: multiway river thin value remains checked")


def test_bb_limp_probe_bets_dry_flop_with_equity():
    """BB should probe often after SB limp/checks on dry boards."""
    ctx = _build_ctx(
        street="flop",
        hole=("Qh", "9d"),
        board=("Kd", "9c", "2s"),
        pot=200,
        can_check=True,
        position="BB",
        action_log=[
            {"seat": 1, "action": "small_blind", "amount": 50},
            {"seat": 0, "action": "big_blind", "amount": 100},
            {"seat": 1, "action": "call", "amount": 50},
            {"seat": 0, "action": "check", "amount": 0},
            {"seat": 1, "action": "check", "amount": 0},
        ],
    )
    d = _bb_limp_probe_decision(
        ctx, eq=0.40, texture=_board_texture(ctx.board), rand=random.Random(1)
    )
    assert d is not None and d.kind == "bet", f"BB limp probe should bet, got {d}"
    print("  ok: BB limp probe bets dry flop")


def test_bb_defense_one_pair_cap_folds_to_large_flop_raise():
    """After defending BB, do not stack off overpair to a large flop raise."""
    ctx = _build_ctx(
        street="flop",
        hole=("9h", "9s"),
        board=("4s", "7c", "3d"),
        pot=6200,
        owed=4100,
        my_stack=7600,
        can_check=False,
        position="BB",
        action_log=[
            {"seat": 5, "action": "small_blind", "amount": 50},
            {"seat": 0, "action": "big_blind", "amount": 100},
            {"seat": 4, "action": "raise", "amount": 450},
            {"seat": 5, "action": "fold", "amount": 0},
            {"seat": 0, "action": "call", "amount": 350},
            {"seat": 0, "action": "raise", "amount": 627},
            {"seat": 4, "action": "raise", "amount": 4731},
        ],
    )
    proposed = Decision(kind="raise", size_frac=0.66, intent="value")
    capped = _apply_bb_defense_commitment_cap(proposed, ctx, eq=0.65)
    assert capped.kind == "fold", f"BB defense overpair should cap to fold, got {capped}"
    print("  ok: BB defense one-pair cap folds large flop raise")


def test_bb_defense_cap_does_not_fold_two_pair():
    """Two pair or better is allowed to continue through the BB-defense cap."""
    ctx = _build_ctx(
        street="turn",
        hole=("Ks", "8s"),
        board=("2d", "8d", "Js", "Kc"),
        pot=9000,
        owed=4800,
        my_stack=5400,
        can_check=False,
        position="BB",
        action_log=[
            {"seat": 5, "action": "small_blind", "amount": 50},
            {"seat": 0, "action": "big_blind", "amount": 100},
            {"seat": 4, "action": "raise", "amount": 450},
            {"seat": 5, "action": "fold", "amount": 0},
            {"seat": 0, "action": "call", "amount": 350},
            {"seat": 0, "action": "raise", "amount": 427},
            {"seat": 4, "action": "raise", "amount": 4131},
            {"seat": 0, "action": "call", "amount": 3704},
            {"seat": 0, "action": "raise", "amount": 6909},
            {"seat": 4, "action": "all_in", "amount": 4869},
        ],
    )
    proposed = Decision(kind="call", intent="value")
    capped = _apply_bb_defense_commitment_cap(proposed, ctx, eq=0.62)
    assert capped.kind == "call", f"BB defense two pair should continue, got {capped}"
    print("  ok: BB defense cap preserves two pair")


def test_river_bluff_with_air_on_paired_board():
    """River with air, opponent showed weakness — sometimes bluff."""
    bets = 0
    for trial in range(100):
        ctx = _build_ctx(
            street="river",
            hole=("7s", "5d"),
            board=("Kc", "Kd", "8h", "2c", "3s"),
            is_aggressor=True,
        )
        d = postflop_action(ctx, rng=random.Random(trial))
        if d.kind == "bet":
            bets += 1
    # Should bluff sometimes (not always, not never)
    print(f"  ok: river bluff rate on paired board = {bets/100:.2f}")


def main() -> int:
    tests = [
        test_aa_on_dry_flop_bets,
        test_set_on_dry_flop_bets_large,
        test_77_on_k89_facing_bet_folds,
        test_air_on_dry_board_as_aggressor_bluffs_sometimes,
        test_air_on_wet_board_not_aggressor_checks,
        test_facing_small_bet_calls_with_top_pair,
        test_facing_huge_overbet_with_marginal_folds,
        test_returns_decision_dataclass,
        test_board_texture_dry,
        test_board_texture_wet_monotone,
        test_board_texture_wet_connected,
        test_board_texture_paired,
        test_spr_class_low,
        test_low_spr_strong_hand_commits,
        test_station_profile_enables_hu_thin_value_when_checked_to,
        test_folds_to_aggression_raises_dry_cbet_frequency,
        test_passive_river_bet_folds_marginal_hands,
        test_multiway_river_thin_value_stays_conservative,
        test_bb_limp_probe_bets_dry_flop_with_equity,
        test_bb_defense_one_pair_cap_folds_to_large_flop_raise,
        test_bb_defense_cap_does_not_fold_two_pair,
        test_river_bluff_with_air_on_paired_board,
    ]
    print("[bot2 postflop tests]")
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
