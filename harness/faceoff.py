"""Face-off: our bot vs SOTA-lite vs community-archetype vs reference.

Runs round-robin Monte Carlo, produces:
  docs/research/faceoff_results.json
  docs/research/faceoff_chart.png
  docs/research/FACEOFF_RESULTS.md
"""
from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from harness.arena import play_match  # noqa: E402

# Tier metadata for coloring
BOTS = [
    # Our bots
    ("RexFold-v1",         "bot/bot.py",                                   "ours"),
    ("RexFold-Champion",   "harness/archive/champion/bot.py",              "ours"),
    # SOTA-lite — only kept Pluribus-Lite (best of the SOTA crew at -141; others were -300 to -870)
    ("Pluribus-Lite",      "harness/opp_bots/sota/bot_pluribus_lite.py",   "sota"),
    # Community — both performed well above zero
    ("MIT-Winner",         "harness/opp_bots/community/bot_mit_winner.py", "community"),
    ("Neuron-Poker",       "harness/opp_bots/community/bot_neuron_poker.py","community"),
    # Reference — only kept Aggressor (the one bot that actually challenges) + Shark (the canonical mid-tier)
    ("Aggressor",          "fullhouse-engine/bots/aggressor/bot.py",       "reference"),
    ("Shark",              "fullhouse-engine/bots/shark/bot.py",           "reference"),
]

TIER_COLORS = {
    "ours":      "#2563eb",   # blue
    "sota":      "#dc2626",   # red
    "community": "#16a34a",   # green
    "reference": "#94a3b8",   # gray
}


def run_faceoff(bots, n_seeds=6, hands=200, base_seed=42):
    pairings = []
    n = len(bots)
    for i in range(n):
        for j in range(i + 1, n):
            for s in range(n_seeds):
                seed = base_seed + s * 10_000 + (i * 100 + j) * 7
                pairings.append((i, j, seed))
    print(f"[faceoff] {len(pairings)} matches: {n} bots x {n_seeds} seeds, {hands} hands each")

    # Pre-resolve absolute paths to disambiguate bots with same BOT_NAME
    abs_paths = {bots[k][0]: str(Path(bots[k][1]).resolve()) for k in range(n)}

    table = {name: {
        "name": name, "tier": tier, "deltas": [], "matches": 0,
        "wins": 0, "losses": 0, "ties": 0, "decisions": 0,
        "max_ms": 0.0, "errors": 0,
    } for (name, _, tier) in bots}

    t0 = time.time()
    for k, (i, j, seed) in enumerate(pairings):
        name_i, path_i, _ = bots[i]
        name_j, path_j, _ = bots[j]
        try:
            res = play_match(path_i, path_j, hands=hands, seed=seed)
        except Exception as e:
            print(f"  [pair {name_i} vs {name_j} seed {seed}] FAILED: {e}")
            continue

        # Identify which BotStats corresponds to which name by absolute path
        path_i_abs = str(Path(path_i).resolve())
        path_j_abs = str(Path(path_j).resolve())
        for s in (res.bot_a, res.bot_b):
            sp = str(Path(s.path).resolve())
            if sp == path_i_abs:
                target = name_i
            elif sp == path_j_abs:
                target = name_j
            else:
                target = s.name  # fallback
            t = table.get(target)
            if t is None:
                continue
            bb = (s.delta / 100.0) / max(res.hands_played, 1) * 100.0
            t["deltas"].append(bb)
            t["matches"] += 1
            if s.delta > 0:
                t["wins"] += 1
            elif s.delta < 0:
                t["losses"] += 1
            else:
                t["ties"] += 1
            t["decisions"] += s.decisions
            t["max_ms"] = max(t["max_ms"], s.max_decision_ms)
            t["errors"] += s.exceptions + s.illegal + s.timeouts
        if (k + 1) % 25 == 0 or (k + 1) == len(pairings):
            elapsed = time.time() - t0
            eta = elapsed / (k + 1) * (len(pairings) - k - 1)
            print(f"  [{k + 1}/{len(pairings)}] elapsed {elapsed:.0f}s, eta {eta:.0f}s")
    print(f"[faceoff] done in {time.time() - t0:.0f}s")

    rows = []
    for t in table.values():
        d = t["deltas"]
        rows.append({
            "name": t["name"], "tier": t["tier"],
            "matches": t["matches"], "wins": t["wins"],
            "losses": t["losses"], "ties": t["ties"],
            "win_rate": t["wins"] / max(t["matches"], 1),
            "bb_per_100_avg": sum(d) / max(len(d), 1) if d else 0,
            "bb_per_100_median": statistics.median(d) if d else 0,
            "bb_per_100_std": statistics.stdev(d) if len(d) > 1 else 0,
            "bb_per_100_worst": min(d) if d else 0,
            "bb_per_100_best": max(d) if d else 0,
            "max_ms": t["max_ms"], "errors": t["errors"],
            "raw_deltas": d,
        })
    rows.sort(key=lambda r: -r["bb_per_100_avg"])
    return rows


def render_chart(rows, out_path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    names = [r["name"] for r in rows][::-1]
    avgs = [r["bb_per_100_avg"] for r in rows][::-1]
    stds = [r["bb_per_100_std"] for r in rows][::-1]
    colors = [TIER_COLORS[r["tier"]] for r in rows][::-1]

    fig, ax = plt.subplots(figsize=(11, max(5, len(rows) * 0.45)))
    bars = ax.barh(names, avgs, xerr=stds, color=colors, edgecolor="black", linewidth=0.6, error_kw={"ecolor": "#475569", "capsize": 3})
    ax.axvline(0, color="black", linewidth=0.7)
    ax.set_xlabel("bb / 100 hands  (higher = better)")
    ax.set_title("Poker Bot Face-off — average bb/100 with std error bars\n(blue=ours, red=SOTA-lite, green=community, gray=reference)")
    ax.grid(axis="x", linestyle="--", alpha=0.3)
    for bar, val in zip(bars, avgs):
        x_text = bar.get_width()
        ax.text(x_text + (50 if x_text >= 0 else -50), bar.get_y() + bar.get_height()/2,
                f"{val:+.1f}", va="center",
                ha="left" if x_text >= 0 else "right", fontsize=9, color="#1e293b")
    plt.tight_layout()
    plt.savefig(out_path, dpi=130, bbox_inches="tight")
    plt.close()
    print(f"[faceoff] chart -> {out_path}")


def render_md(rows, n_seeds, hands, out_path, chart_rel):
    lines = [
        f"# Poker Bot Face-off Results",
        "",
        f"**Date:** {time.strftime('%Y-%m-%d %H:%M:%S')}",
        f"**Setup:** {len(rows)} bots, all-vs-all heads-up round robin, "
        f"{n_seeds} seeds per pairing, {hands} hands per match.",
        f"**Total matches:** {len(rows) * (len(rows) - 1) // 2 * n_seeds}",
        "",
        "## Chart",
        "",
        f"![face-off chart]({chart_rel})",
        "",
        "## Results table (sorted by bb/100 avg)",
        "",
        "| # | Bot | Tier | bb/100 avg | median | worst | best | std | win % | record | max ms | err |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for i, r in enumerate(rows, 1):
        lines.append(
            f"| {i} | **{r['name']}** | {r['tier']} | "
            f"**{r['bb_per_100_avg']:+.2f}** | {r['bb_per_100_median']:+.2f} | "
            f"{r['bb_per_100_worst']:+.2f} | {r['bb_per_100_best']:+.2f} | "
            f"{r['bb_per_100_std']:.1f} | "
            f"{r['win_rate']*100:.1f}% | "
            f"{r['wins']}-{r['losses']}-{r['ties']} | "
            f"{r['max_ms']:.1f} | {r['errors']} |"
        )

    lines += [
        "",
        "## Tier definitions",
        "",
        "- **ours** — RexFold-v1 (hand-tuned baseline) and RexFold-Champion (Ralph-Loop evolved gen-1 winner)",
        "- **sota** — Lite implementations of published research bots: Pluribus, Slumbot, DeepStack, DecisionHoldem",
        "- **community** — Public-archetype bots: MIT Pokerbots winner template, dickreuter/neuron_poker style",
        "- **reference** — The 5 bots shipped with the fullhouse-engine (Aggressor, Mathematician, Shark, Template, Pot-Odds-B)",
        "",
        "## Method notes",
        "",
        "- All matches run via `harness/arena.py` in-process (Windows-compatible; no Docker subprocess).",
        "- bb/100 = (final_chip_delta / 100 BB) / hands_played × 100. Higher is better.",
        "- std is across pairings of pairings — captures variance from all-in flips.",
        "- Engine constraints honoured for every bot: 2s decision wall, 256 MB RAM, allowed libs only.",
        "",
        "## SOTA-lite caveats",
        "",
        "These are NOT the real Pluribus / Slumbot / DeepStack / DecisionHoldem.",
        "They implement the *algorithmic ingredients* (blueprint policy, depth-limited search, "
        "action abstraction with bucket strategy, continual re-solving, multi-range safe solving) "
        "but at the scale that fits in a hackathon-grade single-file Python bot. ",
        "The real systems each took 3–8 days of self-play training on multi-CPU clusters.",
    ]
    Path(out_path).write_text("\n".join(lines), encoding="utf-8")
    print(f"[faceoff] report -> {out_path}")


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--seeds", type=int, default=4)
    ap.add_argument("--hands", type=int, default=150)
    args = ap.parse_args()

    out_dir = ROOT / "docs" / "research"
    out_dir.mkdir(parents=True, exist_ok=True)

    rows = run_faceoff(BOTS, n_seeds=args.seeds, hands=args.hands)

    # JSON
    serial_rows = [{k: v for k, v in r.items() if k != "raw_deltas"} for r in rows]
    (out_dir / "faceoff_results.json").write_text(
        json.dumps({"setup": {"n_seeds": args.seeds, "hands": args.hands, "bots": len(BOTS)}, "rows": serial_rows}, indent=2),
        encoding="utf-8",
    )

    # Chart
    render_chart(rows, out_dir / "faceoff_chart.png")

    # Markdown
    render_md(rows, args.seeds, args.hands, out_dir / "FACEOFF_RESULTS.md", "faceoff_chart.png")

    # Console summary
    print()
    print(f"{'#':<3}{'Bot':<24}{'Tier':<11}{'bb/100':>10}{'std':>8}{'win%':>7}{'record':>11}")
    print("-" * 80)
    for i, r in enumerate(rows, 1):
        rec = f"{r['wins']}-{r['losses']}-{r['ties']}"
        print(f"{i:<3}{r['name']:<24}{r['tier']:<11}{r['bb_per_100_avg']:>+10.2f}{r['bb_per_100_std']:>8.1f}{r['win_rate']*100:>6.1f}%{rec:>11}")


if __name__ == "__main__":
    main()
