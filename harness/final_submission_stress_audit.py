"""Final no-zoo stress audit for the current submission bot.

This audit is hand-history and scenario based:
  - top N replayable Qualifier II winning hands
  - top N replayable Qualifier II losing hands
  - synthetic avoidable-bust and value-preservation scenarios

It intentionally does not run against the zoo.

Usage:
  python harness/final_submission_stress_audit.py \
    --log-dir /path/to/game-logs \
    --submission submission/bot.py
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.qualifier_log_variant_replay import collect


MARGINAL_MADE = {
    "top_pair_weak_kicker",
    "top_pair_medium_kicker",
    "second_pair",
    "weak_pair",
    "board_pair_only",
    "underpair",
    "high_card",
    "board_assisted_two_pair",
    "pocket_pair_board_pair",
    "pocket_pair_double_paired_board",
    "board_two_pair_only",
}
STRONG_MADE = {"full_house_plus", "flush", "set", "straight", "true_two_pair", "overpair"}
CONTINUE_ACTIONS = {"call", "raise", "all_in", "bet"}
STACKOFF_ACTIONS = {"raise", "all_in"}


def _load_bot(path: Path):
    spec = importlib.util.spec_from_file_location("stress_submission", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _decision_dist(mod, state: dict, samples: int) -> dict[str, int]:
    out: dict[str, int] = {}
    for i in range(samples):
        reset = getattr(mod, "reset_match_state", None)
        if callable(reset):
            reset()
        random.seed(i)
        action = mod.decide(copy.deepcopy(state))
        key = json.dumps(action, sort_keys=True)
        out[key] = out.get(key, 0) + 1
    return {k: out[k] for k in sorted(out)}


def _majority_action(dist: dict[str, int]) -> dict:
    if not dist:
        return {"action": "none"}
    key = max(dist, key=lambda k: (dist[k], k))
    return json.loads(key)


def _context_features(mod, state: dict) -> dict:
    ctx = mod.HandContext.from_state(state)
    profile = mod._finals_hand_profile(ctx)
    danger = mod._finals_board_danger(ctx)
    pressure = mod._finals_pressure(ctx)
    return {
        "made": profile.get("made"),
        "has_flush": bool(profile.get("has_flush")),
        "full_house_plus": bool(profile.get("full_house_plus")),
        "danger": danger,
        "pressure": {
            k: pressure[k]
            for k in (
                "bet_frac",
                "commit_after",
                "stack_frac",
                "terminal_non_forced",
                "price_large",
                "stack_risk",
                "large",
                "jam",
                "second_raise",
                "opp_raise_after_hero_bet",
                "multi_street",
                "extreme",
            )
        },
        "spr": ctx.spr,
    }


def _is_unsafe_loss_decision(features: dict, action: dict, state: dict) -> tuple[bool, str]:
    act = action.get("action")
    made = features["made"]
    danger = features["danger"]
    pressure = features["pressure"]
    owed = state.get("amount_owed", 0) or 0
    stack = state.get("your_stack", 0) or 0
    can_check = bool(state.get("can_check"))
    street = state.get("street")

    if act not in CONTINUE_ACTIONS:
        return False, ""

    if street in ("turn", "river") and made in MARGINAL_MADE:
        if pressure["terminal_non_forced"] or pressure["extreme"] or pressure["second_raise"]:
            return True, f"marginal {made} continues into terminal/extreme pressure"
        if act in STACKOFF_ACTIONS and (pressure["large"] or pressure["opp_raise_after_hero_bet"]):
            return True, f"marginal {made} escalates into large pressure"
        if can_check and owed <= 0 and act in STACKOFF_ACTIONS:
            return True, f"marginal {made} bets/raises when showdown is available"

    if danger["four_flush"] and not features["has_flush"] and not features["full_house_plus"]:
        if act in STACKOFF_ACTIONS or (owed > 0 and owed >= max(stack * 0.45, 1)):
            return True, "non-flush continues big on four-flush board"

    if danger["super_connected"] and made in MARGINAL_MADE | {"trips"}:
        if act in STACKOFF_ACTIONS or pressure["terminal_non_forced"]:
            return True, f"{made} continues big on super-connected board"

    return False, ""


def _hand_summary(mod, hand: dict, samples: int, bucket: str) -> dict:
    decision_rows = []
    unsafe = []
    nonfold_count = 0
    aggressive_count = 0
    for idx, decision in enumerate(hand["decisions"]):
        state = decision["state"]
        dist = _decision_dist(mod, state, samples)
        majority = _majority_action(dist)
        features = _context_features(mod, state) if state.get("street") in ("flop", "turn", "river") else {}
        if majority.get("action") != "fold":
            nonfold_count += 1
        if majority.get("action") in {"raise", "all_in", "bet"}:
            aggressive_count += 1
        bad, reason = (False, "")
        if bucket == "loss" and features:
            bad, reason = _is_unsafe_loss_decision(features, majority, state)
        if bad:
            unsafe.append({"idx": idx, "reason": reason})
        decision_rows.append({
            "idx": idx,
            "street": decision["street"],
            "actual": decision["actual"],
            "board": state["community_cards"],
            "pot": state["pot"],
            "owed": state["amount_owed"],
            "stack": state["your_stack"],
            "majority": majority,
            "dist": dist,
            "made": features.get("made") if features else "preflop",
            "unsafe_reason": reason,
        })

    last = decision_rows[-1] if decision_rows else None
    return {
        "round": hand["round"],
        "match": hand["match"][:8],
        "hand": hand["hand"],
        "delta": hand["delta"],
        "before": hand["before"],
        "after": hand["after"],
        "hole": hand["hole"],
        "board": hand["board"],
        "last_majority": last["majority"] if last else {},
        "last_made": last["made"] if last else None,
        "last_street": last["street"] if last else None,
        "n_decisions": len(decision_rows),
        "nonfold_decisions": nonfold_count,
        "aggressive_decisions": aggressive_count,
        "unsafe": unsafe,
        "decisions": decision_rows,
    }


def _players(stack=10_000, opp=30_000):
    return [
        {"seat": 0, "bot_id": "hero", "stack": stack, "is_folded": False, "is_all_in": False, "state": "active"},
        {"seat": 1, "bot_id": "opp", "stack": opp, "is_folded": False, "is_all_in": False, "state": "active"},
    ]


def _base_log():
    return [
        {"seat": 0, "action": "small_blind", "amount": 50},
        {"seat": 1, "action": "big_blind", "amount": 100},
        {"seat": 0, "action": "raise", "amount": 250},
        {"seat": 1, "action": "call", "amount": 150},
        {"seat": 1, "action": "check", "amount": 0},
        {"seat": 0, "action": "raise", "amount": 600},
        {"seat": 1, "action": "call", "amount": 600},
    ]


def _qt_log(include_four_bet=True, include_call=True):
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
        actions += [
            {"seat": 0, "action": "raise", "amount": 6265},
            {"seat": 1, "action": "raise", "amount": 15643},
        ]
    if include_call:
        actions.append({"seat": 0, "action": "call", "amount": 9378})
    return actions


def _state(
    street: str,
    hole: list[str],
    board: list[str],
    pot: int,
    owed: int,
    stack: int,
    *,
    can_check=False,
    my_bet=0,
    min_raise=100,
    action_log=None,
) -> dict:
    return {
        "street": street,
        "seat_to_act": 0,
        "your_cards": hole,
        "your_stack": stack,
        "your_bet_this_street": my_bet,
        "pot": pot,
        "amount_owed": owed,
        "min_raise_to": min_raise,
        "can_check": can_check,
        "community_cards": board,
        "action_log": action_log or _base_log(),
        "players": _players(stack),
    }


def _scenario_suite() -> list[dict]:
    value_log = _base_log() + [{"seat": 1, "action": "raise", "amount": 2400}]
    return [
        {
            "name": "QT second pair turn raise-war first raise",
            "kind": "avoid_bust",
            "state": _state("turn", ["Tc", "Qh"], ["4d", "3c", "Ac", "Qs"], 5092, 1968, 20396, my_bet=937, min_raise=5810, action_log=_qt_log(False, False)),
            "allowed": {"call", "fold"},
        },
        {
            "name": "QT second pair turn 4-bet",
            "kind": "avoid_bust",
            "state": _state("turn", ["Tc", "Qh"], ["4d", "3c", "Ac", "Qs"], 23158, 9378, 15068, my_bet=6265, min_raise=31286, action_log=_qt_log(True, False)),
            "allowed": {"fold"},
        },
        {
            "name": "QT second pair checked-to river after raise-war",
            "kind": "avoid_bust",
            "state": _state("river", ["Tc", "Qh"], ["4d", "3c", "Ac", "Qs", "8c"], 32536, 0, 5690, can_check=True, action_log=_qt_log(True, True)),
            "allowed": {"check"},
        },
        {
            "name": "Top pair no flush on four-flush board",
            "kind": "avoid_bust",
            "state": _state("river", ["Kd", "Qs"], ["Kh", "9h", "3h", "2h", "7c"], 13000, 8000, 10000, min_raise=16000, action_log=_base_log() + [{"seat": 1, "action": "raise", "amount": 8000}]),
            "allowed": {"fold"},
        },
        {
            "name": "Trips on super-connected board",
            "kind": "avoid_bust",
            "state": _state("river", ["8d", "2d"], ["8h", "8c", "9s", "Ts", "Js"], 16000, 10000, 12000, min_raise=20000, action_log=_base_log() + [{"seat": 1, "action": "raise", "amount": 10000}]),
            "allowed": {"fold"},
        },
        {
            "name": "Straight on four-flush board",
            "kind": "avoid_bust",
            "state": _state("river", ["Kc", "Qd"], ["Th", "9h", "Js", "5h", "6h"], 22000, 15000, 18000, min_raise=30000, action_log=_base_log() + [{"seat": 1, "action": "raise", "amount": 15000}]),
            "allowed": {"fold"},
        },
        {
            "name": "Full house facing jam",
            "kind": "value",
            "state": _state("river", ["8d", "8s"], ["8h", "Tc", "Td", "4h", "2h"], 18000, 9000, 12000, min_raise=18000, action_log=_base_log() + [{"seat": 1, "action": "all_in", "amount": 9000}]),
            "forbidden": {"fold"},
        },
        {
            "name": "Nut flush on four-flush board",
            "kind": "value",
            "state": _state("river", ["Ah", "2d"], ["Kh", "Qh", "7h", "3h", "2c"], 12000, 4000, 10000, min_raise=8000, action_log=_base_log() + [{"seat": 1, "action": "raise", "amount": 4000}]),
            "forbidden": {"fold"},
        },
        {
            "name": "Clean set on turn pressure",
            "kind": "value",
            "state": _state("turn", ["8s", "8h"], ["8c", "9d", "2h", "5s"], 6500, 2500, 11000, my_bet=900, min_raise=5000, action_log=value_log),
            "forbidden": {"fold"},
        },
        {
            "name": "AA dry overpair normal pressure",
            "kind": "value",
            "state": _state("turn", ["As", "Ah"], ["Kc", "7d", "2s", "5h"], 5000, 1800, 12000, min_raise=3600, action_log=_base_log() + [{"seat": 1, "action": "raise", "amount": 1800}]),
            "forbidden": {"fold"},
        },
    ]


def _run_scenarios(mod, samples: int) -> list[dict]:
    rows = []
    for scenario in _scenario_suite():
        dist = _decision_dist(mod, scenario["state"], samples)
        majority = _majority_action(dist)
        action = majority.get("action")
        if scenario["kind"] == "avoid_bust":
            passed = action in scenario["allowed"]
        else:
            passed = action not in scenario["forbidden"]
        rows.append({
            "name": scenario["name"],
            "kind": scenario["kind"],
            "majority": majority,
            "dist": dist,
            "passed": passed,
        })
    return rows


def _fmt_action(action: dict) -> str:
    if not action:
        return ""
    if "amount" in action:
        return f"{action.get('action')} {action.get('amount')}"
    return str(action.get("action"))


def _write_markdown(report: dict, out: Path) -> None:
    lines = [
        "# Final Submission Stress Audit",
        "",
        f"Submission: `{report['submission']}`",
        f"Hash: `{report['hash']}`",
        f"Samples per decision: `{report['samples']}`",
        "",
        "## Summary",
        "",
        f"- Qualifier II replayable delta hands: `{report['n_replayable_delta_hands']}` across `{report['n_unique_matches']}` matches.",
        f"- Top-loss unsafe current decisions: `{report['summary']['unsafe_top_losses']}` / `{len(report['top_losses'])}`.",
        f"- Top-win hands with majority fold at last decision: `{report['summary']['top_win_last_folds']}` / `{len(report['top_wins'])}`.",
        f"- Synthetic scenario pass rate: `{report['summary']['scenario_passed']}` / `{len(report['scenarios'])}`.",
        "",
        "## Synthetic Scenarios",
        "",
        "| Scenario | Kind | Pass | Majority |",
        "|---|---:|---:|---|",
    ]
    for row in report["scenarios"]:
        lines.append(f"| {row['name']} | {row['kind']} | {row['passed']} | `{_fmt_action(row['majority'])}` |")

    for key, title in (("top_losses", "Top 50 Losses"), ("top_wins", "Top 50 Wins")):
        lines += [
            "",
            f"## {title}",
            "",
            "| # | R | Match | Hand | Delta | Hole | Board | Last Street | Last Made | Last Majority | Unsafe |",
            "|---:|---:|---|---:|---:|---|---|---|---|---|---|",
        ]
        for i, row in enumerate(report[key], 1):
            unsafe = "; ".join(item["reason"] for item in row["unsafe"]) if row["unsafe"] else ""
            lines.append(
                f"| {i} | {row['round']} | {row['match']} | {row['hand']} | {row['delta']:+,} | "
                f"{' '.join(row['hole'])} | {' '.join(row['board'])} | {row['last_street']} | "
                f"{row['last_made']} | `{_fmt_action(row['last_majority'])}` | {unsafe} |"
            )
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-dir", required=True)
    parser.add_argument("--submission", default="submission/bot.py")
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--top", type=int, default=50)
    parser.add_argument("--out-json", default="harness/archive/final_submission_stress_audit.json")
    parser.add_argument("--out-md", default="harness/archive/final_submission_stress_audit.md")
    args = parser.parse_args()

    submission = Path(args.submission).resolve()
    mod = _load_bot(submission)
    hands, n_matches = collect(Path(args.log_dir))
    top_losses = sorted(hands, key=lambda h: h["delta"])[:args.top]
    top_wins = sorted(hands, key=lambda h: -h["delta"])[:args.top]
    loss_rows = [_hand_summary(mod, h, args.samples, "loss") for h in top_losses]
    win_rows = [_hand_summary(mod, h, args.samples, "win") for h in top_wins]
    scenarios = _run_scenarios(mod, args.samples)
    digest = __import__("hashlib").sha256(submission.read_bytes()).hexdigest()

    report = {
        "submission": str(submission),
        "hash": digest,
        "samples": args.samples,
        "n_unique_matches": n_matches,
        "n_replayable_delta_hands": len(hands),
        "top_losses": loss_rows,
        "top_wins": win_rows,
        "scenarios": scenarios,
        "summary": {
            "unsafe_top_losses": sum(1 for row in loss_rows if row["unsafe"]),
            "top_win_last_folds": sum(1 for row in win_rows if row["last_majority"].get("action") == "fold"),
            "scenario_passed": sum(1 for row in scenarios if row["passed"]),
        },
    }

    out_json = Path(args.out_json)
    out_md = Path(args.out_md)
    out_json.parent.mkdir(parents=True, exist_ok=True)
    out_json.write_text(json.dumps(report, indent=2), encoding="utf-8")
    _write_markdown(report, out_md)

    print(f"[wrote] {out_json}")
    print(f"[wrote] {out_md}")
    print(
        "summary:",
        f"unsafe_top_losses={report['summary']['unsafe_top_losses']}/{len(loss_rows)}",
        f"top_win_last_folds={report['summary']['top_win_last_folds']}/{len(win_rows)}",
        f"scenarios={report['summary']['scenario_passed']}/{len(scenarios)}",
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
