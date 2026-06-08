"""Paired A/B sweep for two subject bot files across fixed 6-max fields."""
from __future__ import annotations

import argparse
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness.match_log import play_logged_match


FIELDS = {
    "normal_reference": [
        "fullhouse-engine/bots/shark/bot.py",
        "fullhouse-engine/bots/aggressor/bot.py",
        "fullhouse-engine/bots/mathematician/bot.py",
        "fullhouse-engine/bots/ref_bot_2/bot.py",
        "fullhouse-engine/bots/template/bot.py",
    ],
    "mixed_zoo": [
        "harness/opp_bots/hybrid/steady_solid.py",
        "harness/opp_bots/human/calling_station.py",
        "harness/opp_bots/ai/ai_archetype_v2.py",
        "harness/opp_bots/sota/bot_deepstack_lite.py",
        "harness/opp_bots/community/bot_mit_winner.py",
    ],
    "aggro_pressure": [
        "fullhouse-engine/bots/aggressor/bot.py",
        "harness/opp_bots/human/maniac.py",
        "harness/opp_bots/ai/ai_archetype_v3.py",
        "harness/opp_bots/hybrid/level1_exploiter.py",
        "harness/opp_bots/human/buggy_overcall.py",
    ],
    "high_fidelity": [
        "harness/high_fidelity_bots/partial_ports/g5_partial_port.py",
        "harness/high_fidelity_bots/partial_ports/slumbot_partial_port.py",
        "harness/high_fidelity_bots/solver_blueprint/abstract_cfr_blueprint.py",
        "harness/external_bots/champions/g5_champion_style.py",
        "harness/external_bots/champions/gtowizard_mit_style.py",
    ],
    "finals_style": [
        "harness/external_bots/champions/g5_champion_style.py",
        "harness/external_bots/champions/gtowizard_mit_style.py",
        "harness/external_bots/champions/slumbot_cfr_style.py",
        "harness/opp_bots/hybrid/gto_purist.py",
        "harness/opp_bots/hybrid/steady_solid.py",
    ],
}


def _pct(xs: list[int], q: float) -> float:
    if not xs:
        return 0.0
    ordered = sorted(xs)
    if len(ordered) == 1:
        return float(ordered[0])
    pos = (len(ordered) - 1) * q
    lo = int(pos)
    hi = min(lo + 1, len(ordered) - 1)
    frac = pos - lo
    return ordered[lo] * (1 - frac) + ordered[hi] * frac


def _summary(deltas: list[int], errors: int) -> dict:
    return {
        "mean": statistics.mean(deltas) if deltas else 0.0,
        "median": statistics.median(deltas) if deltas else 0.0,
        "p10": _pct(deltas, 0.10),
        "p25": _pct(deltas, 0.25),
        "p75": _pct(deltas, 0.75),
        "p90": _pct(deltas, 0.90),
        "min": min(deltas) if deltas else 0,
        "max": max(deltas) if deltas else 0,
        "busts": sum(1 for d in deltas if d <= -10_000),
        "wins": sum(1 for d in deltas if d > 0),
        "errors": errors,
        "deltas": deltas,
    }


def _run_subject(subject: Path, opponents: list[str], seed: int, hands: int) -> tuple[int, int]:
    log = play_logged_match([str(subject)] + opponents, subject_index=0, hands=hands, seed=seed)
    delta = log.final_stacks.get(log.subject_id, 0) - 10_000
    return delta, len(log.errors)


def run(base: Path, candidate: Path, seeds: list[int], hands: int, fields: list[str]) -> dict:
    result = {
        "hands": hands,
        "seeds": seeds,
        "base": str(base),
        "candidate": str(candidate),
        "fields": {},
    }
    for field in fields:
        opponents = [str((ROOT / p).resolve()) for p in FIELDS[field]]
        base_deltas: list[int] = []
        cand_deltas: list[int] = []
        base_errors = 0
        cand_errors = 0
        print(f"[field] {field}", flush=True)
        for seed in seeds:
            b_delta, b_errs = _run_subject(base, opponents, seed, hands)
            c_delta, c_errs = _run_subject(candidate, opponents, seed, hands)
            base_deltas.append(b_delta)
            cand_deltas.append(c_delta)
            base_errors += b_errs
            cand_errors += c_errs
            print(f"  seed {seed}: base={b_delta:+,} cand={c_delta:+,} diff={c_delta-b_delta:+,}", flush=True)
        diffs = [c - b for b, c in zip(base_deltas, cand_deltas)]
        result["fields"][field] = {
            "base": _summary(base_deltas, base_errors),
            "candidate": _summary(cand_deltas, cand_errors),
            "paired": {
                "mean": statistics.mean(diffs) if diffs else 0.0,
                "median": statistics.median(diffs) if diffs else 0.0,
                "p10": _pct(diffs, 0.10),
                "p25": _pct(diffs, 0.25),
                "p75": _pct(diffs, 0.75),
                "p90": _pct(diffs, 0.90),
                "min": min(diffs) if diffs else 0,
                "max": max(diffs) if diffs else 0,
                "positive": sum(1 for d in diffs if d > 0),
                "negative": sum(1 for d in diffs if d < 0),
                "zero": sum(1 for d in diffs if d == 0),
                "diffs": diffs,
            },
        }
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--hands", type=int, default=800)
    parser.add_argument("--seeds", type=int, default=20)
    parser.add_argument("--seed-base", type=int, default=9000)
    parser.add_argument("--seed-step", type=int, default=100)
    parser.add_argument("--fields", nargs="*", default=list(FIELDS))
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    seeds = [args.seed_base + i * args.seed_step for i in range(args.seeds)]
    report = run(Path(args.base).resolve(), Path(args.candidate).resolve(), seeds, args.hands, args.fields)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[wrote] {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
