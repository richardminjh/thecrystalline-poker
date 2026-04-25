"""Sweep Aggressor's raise-frequency parameter from 0.0 to 1.0.

Aggressor's only knob: `if random.random() < FREQ: raise else check/call`.
At FREQ=0.0 it's a pure caller. At FREQ=1.0 it always raises.
At FREQ=0.7 (current) it's the bot we've been testing against.

For each FREQ value, run a tournament against the field and report avg EV.
Output: harness/archive/sweep_results.json + matplotlib chart.
"""
from __future__ import annotations
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))

from harness.arena import play_match  # noqa: E402

# Field: a balanced opponent set (skip Aggressor itself since it's the variable)
OPPONENTS = [
    ("RexFold-v1",      "bot/bot.py"),
    ("Pluribus-Lite",   "harness/opp_bots/sota/bot_pluribus_lite.py"),
    ("MIT-Winner",      "harness/opp_bots/community/bot_mit_winner.py"),
    ("Neuron-Poker",    "harness/opp_bots/community/bot_neuron_poker.py"),
    ("Shark",           "fullhouse-engine/bots/shark/bot.py"),
    ("Mathematician",   "fullhouse-engine/bots/mathematician/bot.py"),
    ("Slumbot-Lite",    "harness/opp_bots/sota/bot_slumbot_lite.py"),
]

# Sweep values
FREQS = [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6, 0.65, 0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0]

# Hands per pairing
HANDS = 200
SEEDS = 5


def make_aggressor_path(freq: float) -> Path:
    """Materialise an Aggressor variant with the given raise frequency."""
    out_dir = ROOT / "harness" / "_sweep_bots"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"aggressor_freq_{int(freq*1000):04d}.py"
    code = f'''"""Aggressor with raise frequency = {freq}"""
import random
BOT_NAME = "Aggressor-{freq:.2f}"

def decide(state):
    stack = state["your_stack"]
    min_r = state["min_raise_to"]
    if random.random() < {freq}:
        raise_to = min(min_r * random.randint(2, 4), stack + state["your_bet_this_street"])
        raise_to = max(raise_to, min_r)
        return {{"action": "raise", "amount": raise_to}}
    if state["can_check"]:
        return {{"action": "check"}}
    return {{"action": "call"}}
'''
    path.write_text(code, encoding="utf-8")
    return path


def evaluate_freq(freq: float, opponents, hands: int, seeds: int) -> dict:
    bot_path = make_aggressor_path(freq)
    deltas: list[float] = []
    bb_per_100 = []
    wins = 0
    matches = 0
    for op_name, op_path in opponents:
        for s in range(seeds):
            seed = 42 + int(freq * 1000) * 13 + s * 1000
            try:
                r = play_match(str(bot_path), op_path, hands=hands, seed=seed)
            except Exception:
                continue
            me = r.bot_a if str(bot_path) in r.bot_a.path or "aggressor_freq" in r.bot_a.path else r.bot_b
            deltas.append(me.delta)
            bb_per_100.append((me.delta / 100.0) / max(r.hands_played, 1) * 100.0)
            if me.delta > 0:
                wins += 1
            matches += 1
    avg_delta = sum(deltas) / max(len(deltas), 1)
    avg_bb = sum(bb_per_100) / max(len(bb_per_100), 1)
    return {
        "freq": freq,
        "matches": matches,
        "wins": wins,
        "win_rate": wins / max(matches, 1),
        "avg_delta": avg_delta,
        "avg_bb_per_100": avg_bb,
        "deltas": deltas,
    }


def main() -> None:
    print(f"=== Aggressor frequency sweep: {len(FREQS)} values x {len(OPPONENTS)} opps x {SEEDS} seeds = {len(FREQS) * len(OPPONENTS) * SEEDS} matches ===")
    t0 = time.time()
    results = []
    for freq in FREQS:
        t_freq = time.time()
        r = evaluate_freq(freq, OPPONENTS, HANDS, SEEDS)
        results.append(r)
        print(f"  freq={freq:.2f}  avg_delta={r['avg_delta']:+8.0f}  bb/100={r['avg_bb_per_100']:+7.2f}  win%={r['win_rate']*100:5.1f}%  ({time.time()-t_freq:.1f}s)")
    print(f"\nDone in {time.time() - t0:.0f}s")

    # Find optimum
    results.sort(key=lambda r: -r["avg_delta"])
    print(f"\n=== Top 5 by avg_delta ===")
    for r in results[:5]:
        print(f"  freq={r['freq']:.2f}  avg_delta={r['avg_delta']:+.0f}  bb/100={r['avg_bb_per_100']:+.2f}")

    # Save JSON (sorted by freq for chart)
    results.sort(key=lambda r: r["freq"])
    out_dir = ROOT / "docs" / "research"
    out_dir.mkdir(parents=True, exist_ok=True)
    serial = [{k: v for k, v in r.items() if k != "deltas"} for r in results]
    (out_dir / "aggressor_sweep.json").write_text(json.dumps({
        "hands_per_match": HANDS, "seeds_per_pairing": SEEDS,
        "opponents": [n for n, _ in OPPONENTS],
        "results": serial,
    }, indent=2), encoding="utf-8")

    # Chart
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        freqs = [r["freq"] for r in results]
        deltas = [r["avg_delta"] for r in results]
        bbs = [r["avg_bb_per_100"] for r in results]
        wins = [r["win_rate"] * 100 for r in results]

        fig, ax1 = plt.subplots(figsize=(10, 6))
        color1 = "#dc2626"
        ax1.plot(freqs, deltas, "o-", color=color1, linewidth=2, markersize=7, label="avg chip delta / match")
        ax1.set_xlabel("Aggressor raise frequency", fontsize=12)
        ax1.set_ylabel("Avg chip delta per 200-hand match", color=color1, fontsize=12)
        ax1.tick_params(axis="y", labelcolor=color1)
        ax1.axhline(0, color="black", linewidth=0.5, linestyle="--", alpha=0.5)
        ax1.grid(alpha=0.3)

        ax2 = ax1.twinx()
        color2 = "#2563eb"
        ax2.plot(freqs, wins, "s-", color=color2, linewidth=2, markersize=7, label="win rate %")
        ax2.set_ylabel("Win rate (%)", color=color2, fontsize=12)
        ax2.tick_params(axis="y", labelcolor=color2)
        ax2.set_ylim(0, 100)

        # Annotate optimum
        best = max(results, key=lambda r: r["avg_delta"])
        ax1.annotate(
            f"optimum: freq={best['freq']:.2f}\nEV={best['avg_delta']:+.0f}",
            xy=(best["freq"], best["avg_delta"]),
            xytext=(best["freq"] - 0.15, best["avg_delta"] + 1500),
            fontsize=11, fontweight="bold",
            arrowprops=dict(arrowstyle="->", color="black"),
        )

        plt.title(f"Aggressor raise-frequency sweep — chip EV vs full field\n({len(OPPONENTS)} opponents x {SEEDS} seeds, {HANDS} hands/match)")
        fig.tight_layout()
        chart_path = out_dir / "aggressor_sweep_chart.png"
        plt.savefig(chart_path, dpi=130, bbox_inches="tight")
        plt.close()
        print(f"  chart -> {chart_path}")
    except Exception as e:
        print(f"  chart generation failed: {e}")


if __name__ == "__main__":
    main()
