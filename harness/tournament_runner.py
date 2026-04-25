"""Multi-seed 6-max sweep with aggregate reporting.

Runs the same field across N seeds and reports:
  - Mean / median / std / min / max chip delta for the subject
  - Win rate (fraction of matches where subject ended above starting stack)
  - Bust rate (fraction of matches where subject went to 0)
  - VPIP, PFR for subject (computed from action logs)
  - Decision latency stats

Usage:
  python harness/tournament_runner.py bot2/bot.py shark.py aggressor.py ... --seeds 20 --hands 200
"""
from __future__ import annotations

import argparse
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from harness.match_log import play_logged_match, MatchLog


def _vpip_pfr(log: MatchLog) -> tuple[float, float]:
    """Voluntary Put In Pot % and Pre-Flop Raise % for the subject."""
    hands_seen = 0
    vpip_count = 0
    pfr_count = 0
    for h in log.hands:
        hands_seen += 1
        # Did subject voluntarily put chips in preflop?
        # Walk action log up to first non-preflop action (where current_bet resets).
        # Simpler heuristic: any call/raise/all_in by subject in preflop counts VPIP.
        # We detect "preflop" as actions before the first action that happens
        # after community_cards were dealt — but action_log doesn't have street
        # tags. We reuse bot2's tag_streets if available; otherwise count all.
        try:
            from bot2.util.street import tag_streets
            tagged = tag_streets(h.actions, n_players=h.n_active)
            preflop = [a for a in tagged if a.get("street") == "preflop"]
        except Exception:
            preflop = h.actions
        subject_preflop = [a for a in preflop if a.get("seat") == h.subject_seat]
        # blinds posted automatically don't count for vpip
        non_blind = [
            a for a in subject_preflop
            if a.get("action") not in ("small_blind", "big_blind")
        ]
        if any(a.get("action") in ("call", "raise", "all_in") for a in non_blind):
            vpip_count += 1
        if any(a.get("action") in ("raise", "all_in") for a in non_blind):
            pfr_count += 1
    if hands_seen == 0:
        return 0.0, 0.0
    return vpip_count / hands_seen, pfr_count / hands_seen


def _saw_flop_rate(log: MatchLog) -> float:
    if not log.hands:
        return 0.0
    return sum(1 for h in log.hands if h.saw_flop) / len(log.hands)


def _showdown_rate(log: MatchLog) -> float:
    """Fraction of hands subject saw a showdown (proxy for WTSD)."""
    if not log.hands:
        return 0.0
    seen_flop = [h for h in log.hands if h.saw_flop]
    if not seen_flop:
        return 0.0
    return sum(1 for h in seen_flop if h.saw_showdown) / len(seen_flop)


def _won_at_showdown(log: MatchLog) -> float:
    """Of showdowns subject saw, how often did subject win?"""
    sd_hands = [h for h in log.hands if h.saw_showdown]
    if not sd_hands:
        return 0.0
    wins = sum(
        1 for h in sd_hands
        if any(w.get("bot_id") == log.subject_id for w in h.winners)
    )
    return wins / len(sd_hands)


def run_sweep(
    bot_paths: list[str],
    seeds: list[int],
    hands: int,
    subject_index: int = 0,
) -> dict:
    """Run the same field across multiple seeds. Return aggregate stats."""
    logs: list[MatchLog] = []
    for s in seeds:
        log = play_logged_match(bot_paths, subject_index=subject_index, hands=hands, seed=s)
        logs.append(log)

    # Per-match deltas
    deltas = [log.final_stacks[log.subject_id] - 10000 for log in logs]
    busts = sum(1 for log in logs if log.final_stacks[log.subject_id] <= 0)
    wins = sum(1 for d in deltas if d > 0)

    # VPIP/PFR averaged
    vpips = []
    pfrs = []
    saw_flop_rates = []
    showdown_rates = []
    won_at_showdown_rates = []
    for log in logs:
        v, p = _vpip_pfr(log)
        vpips.append(v)
        pfrs.append(p)
        saw_flop_rates.append(_saw_flop_rate(log))
        showdown_rates.append(_showdown_rate(log))
        won_at_showdown_rates.append(_won_at_showdown(log))

    return {
        "n_seeds": len(seeds),
        "hands_per_match": hands,
        "subject": logs[0].subject_id if logs else None,
        "deltas": deltas,
        "delta_mean": statistics.mean(deltas) if deltas else 0,
        "delta_median": statistics.median(deltas) if deltas else 0,
        "delta_stdev": statistics.stdev(deltas) if len(deltas) > 1 else 0,
        "delta_min": min(deltas) if deltas else 0,
        "delta_max": max(deltas) if deltas else 0,
        "wins": wins,
        "win_rate": wins / len(deltas) if deltas else 0,
        "busts": busts,
        "bust_rate": busts / len(deltas) if deltas else 0,
        "vpip_mean": statistics.mean(vpips) if vpips else 0,
        "pfr_mean": statistics.mean(pfrs) if pfrs else 0,
        "saw_flop_rate_mean": statistics.mean(saw_flop_rates) if saw_flop_rates else 0,
        "showdown_rate_mean": statistics.mean(showdown_rates) if showdown_rates else 0,
        "won_at_showdown_mean": statistics.mean(won_at_showdown_rates) if won_at_showdown_rates else 0,
        "logs": logs,  # raw logs for further analysis
    }


def print_sweep_report(report: dict, label: str = ""):
    print(f"\n=== Sweep: {label} ===")
    print(f"Seeds: {report['n_seeds']} | Hands per match: {report['hands_per_match']} | Subject: {report['subject']}")
    print(f"\nChip delta:")
    print(f"  mean    {report['delta_mean']:>+10,.0f}")
    print(f"  median  {report['delta_median']:>+10,.0f}")
    print(f"  stdev   {report['delta_stdev']:>10,.0f}")
    print(f"  min     {report['delta_min']:>+10,.0f}")
    print(f"  max     {report['delta_max']:>+10,.0f}")
    print(f"\nMatch outcomes:")
    print(f"  wins    {report['wins']}/{report['n_seeds']}  ({report['win_rate']*100:.0f}%)")
    print(f"  busts   {report['busts']}/{report['n_seeds']}  ({report['bust_rate']*100:.0f}%)")
    print(f"\nPlay style (subject's avg over matches):")
    print(f"  VPIP            {report['vpip_mean']*100:>5.1f}%")
    print(f"  PFR             {report['pfr_mean']*100:>5.1f}%")
    print(f"  Saw flop %      {report['saw_flop_rate_mean']*100:>5.1f}%")
    print(f"  Reached SD %    {report['showdown_rate_mean']*100:>5.1f}%   (of flop hands)")
    print(f"  Won at SD %     {report['won_at_showdown_mean']*100:>5.1f}%   (of SD hands)")
    print(f"\nPer-seed deltas: {report['deltas']}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("bots", nargs="+", help="Bot paths (subject = first)")
    parser.add_argument("--seeds", type=int, default=10)
    parser.add_argument("--seed-base", type=int, default=42)
    parser.add_argument("--hands", type=int, default=200)
    parser.add_argument("--label", default="")
    args = parser.parse_args()

    seeds = [args.seed_base + i * 100 for i in range(args.seeds)]
    report = run_sweep(args.bots, seeds=seeds, hands=args.hands)
    print_sweep_report(report, label=args.label or " ".join(Path(b).name for b in args.bots))


if __name__ == "__main__":
    main()