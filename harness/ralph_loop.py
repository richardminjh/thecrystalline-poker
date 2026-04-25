"""Ralph Loop — Observe -> Test -> Improve.

Generation cycle:
  1. OBSERVE: read prior generation's results from harness/archive/
  2. TEST: round-robin current population vs adversary zoo, multi-seed averaged
  3. IMPROVE: select Pareto frontier, mutate + crossover + novelty -> next gen

Designed to run unattended. Writes:
  - harness/archive/gen_NNNN/{population.json, results.json, REPORT.md}
  - harness/archive/champion/  (current best mutated bot, ready to submit)
  - docs/decisions/PROGRESS.md (appended)
"""
from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

ROOT = Path(__file__).parent.parent
HARNESS_DIR = Path(__file__).parent
ARCHIVE_DIR = HARNESS_DIR / "archive"
WORK_DIR = HARNESS_DIR / "_work"  # ephemeral generation bot copies
BOT_SRC = ROOT / "bot"
PROGRESS = ROOT / "docs" / "decisions" / "PROGRESS.md"

sys.path.insert(0, str(ROOT))

from harness.arena import play_match, _load_bot  # noqa: E402
from harness import mutation as mut  # noqa: E402


def adversary_zoo() -> list[Path]:
    """Curated opponents."""
    paths: list[Path] = []
    # Reference engine bots
    eng = ROOT / "fullhouse-engine" / "bots"
    for name in ["template", "aggressor", "mathematician", "shark", "ref_bot_2"]:
        p = eng / name / "bot.py"
        if p.exists():
            paths.append(p)
    # Our zoo
    opp = HARNESS_DIR / "opp_bots"
    for sub in ("human", "ai", "hybrid"):
        d = opp / sub
        if d.exists():
            for f in sorted(d.glob("*.py")):
                if f.name != "__init__.py":
                    paths.append(f)
    return paths


@dataclass
class Fitness:
    bb_per_100_avg: float       # primary fitness — higher is better
    bb_per_100_worst: float     # worst-case across all opponents
    win_rate: float             # fraction of pairings won
    avg_decision_ms: float
    max_decision_ms: float
    illegal_or_exception: int
    samples: int                # total hands played

    def dominates(self, other: "Fitness") -> bool:
        """Pareto: better-or-equal on all axes, strictly better on at least one.

        Axes (higher better): bb_avg, bb_worst, win_rate, -avg_ms, -max_ms, -errors.
        """
        a = [self.bb_per_100_avg, self.bb_per_100_worst, self.win_rate,
             -self.avg_decision_ms, -self.max_decision_ms, -self.illegal_or_exception]
        b = [other.bb_per_100_avg, other.bb_per_100_worst, other.win_rate,
             -other.avg_decision_ms, -other.max_decision_ms, -other.illegal_or_exception]
        better_or_eq = all(x >= y for x, y in zip(a, b))
        strictly_better = any(x > y for x, y in zip(a, b))
        return better_or_eq and strictly_better


def evaluate(bot_path: Path, opponents: list[Path], hands: int, seeds: list[int]) -> Fitness:
    """Heads-up vs each opponent across multiple seeds. Returns Fitness."""
    deltas: list[float] = []
    per_opp_avg: list[float] = []
    decisions = 0
    total_ms = 0.0
    max_ms = 0.0
    errors = 0
    wins = 0
    pairings = 0
    total_hands = 0
    for opp in opponents:
        opp_deltas: list[float] = []
        for s in seeds:
            try:
                res = play_match(bot_path, opp, hands=hands, seed=s)
            except Exception:
                continue
            if res.bot_a.path == str(bot_path):
                me, them = res.bot_a, res.bot_b
            else:
                me, them = res.bot_b, res.bot_a
            # Big blind = 100 chips assumed per engine constants
            bb = 100
            bb_per_100 = (me.delta / bb) / max(res.hands_played, 1) * 100.0
            opp_deltas.append(bb_per_100)
            deltas.append(bb_per_100)
            decisions += me.decisions
            total_ms += me.total_decision_ms
            max_ms = max(max_ms, me.max_decision_ms)
            errors += me.exceptions + me.illegal + me.timeouts
            total_hands += res.hands_played
            if me.delta > 0:
                wins += 1
            pairings += 1
        if opp_deltas:
            per_opp_avg.append(sum(opp_deltas) / len(opp_deltas))

    if not deltas:
        return Fitness(0, 0, 0, 0, 0, 0, 0)

    return Fitness(
        bb_per_100_avg=sum(deltas) / len(deltas),
        bb_per_100_worst=min(per_opp_avg) if per_opp_avg else 0.0,
        win_rate=wins / max(pairings, 1),
        avg_decision_ms=total_ms / max(decisions, 1),
        max_decision_ms=max_ms,
        illegal_or_exception=errors,
        samples=total_hands,
    )


def pareto_frontier(scored: list[tuple[dict, Fitness, Path]]) -> list[tuple[dict, Fitness, Path]]:
    """Return non-dominated members."""
    frontier = []
    for i, (_, fi, _) in enumerate(scored):
        dominated = False
        for j, (_, fj, _) in enumerate(scored):
            if i == j:
                continue
            if fj.dominates(fi):
                dominated = True
                break
        if not dominated:
            frontier.append(scored[i])
    return frontier


def next_generation(
    frontier: list[tuple[dict, Fitness, Path]],
    pop_size: int,
    rng: random.Random,
) -> list[dict]:
    """Build next generation: 50% elitism, 35% mutation, 15% novelty."""
    pop: list[dict] = []
    # Elitism — keep all frontier members
    for genome, _, _ in frontier:
        pop.append(genome)
    # Mutation — perturb random frontier members
    target_mut = int(pop_size * 0.35)
    while len(pop) < len(frontier) + target_mut and frontier:
        parent = rng.choice(frontier)[0]
        pop.append(mut.mutate(parent, sigma=0.15, n_genes=rng.randint(2, 5), rng=rng))
    # Crossover — combine pairs
    if len(frontier) >= 2:
        for _ in range(min(3, pop_size // 8)):
            a, b = rng.sample(frontier, 2)
            pop.append(mut.crossover(a[0], b[0], rng))
    # Novelty — fresh random genomes
    while len(pop) < pop_size:
        pop.append(mut.random_genome(seed=rng.randint(0, 1 << 30)))
    return pop[:pop_size]


def render_report(gen: int, scored: list[tuple[dict, Fitness, Path]], frontier_idx: set[int], duration_s: float) -> str:
    lines = [f"# Generation {gen} - {time.strftime('%Y-%m-%d %H:%M:%S')}",
             f"\nDuration: {duration_s:.1f}s | Population: {len(scored)} | Frontier: {len(frontier_idx)}\n",
             "| # | bb/100 avg | bb/100 worst | win % | avg ms | max ms | err | frontier |",
             "|---|---|---|---|---|---|---|---|"]
    indexed = sorted(enumerate(scored), key=lambda x: -x[1][1].bb_per_100_avg)
    for orig_idx, (_g, f, _p) in indexed:
        mark = "yes" if orig_idx in frontier_idx else ""
        lines.append(
            f"| {orig_idx} | {f.bb_per_100_avg:+.2f} | {f.bb_per_100_worst:+.2f} | "
            f"{f.win_rate*100:.0f}% | {f.avg_decision_ms:.1f} | "
            f"{f.max_decision_ms:.1f} | {f.illegal_or_exception} | {mark} |"
        )
    return "\n".join(lines)


def append_progress(text: str) -> None:
    PROGRESS.parent.mkdir(parents=True, exist_ok=True)
    with PROGRESS.open("a", encoding="utf-8") as f:
        f.write("\n")
        f.write(text)
        f.write("\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--generations", type=int, default=999_999, help="run forever by default")
    p.add_argument("--population", type=int, default=8)
    p.add_argument("--hands", type=int, default=120, help="hands per pairing")
    p.add_argument("--seeds", type=int, default=2, help="seed replicas per pairing")
    p.add_argument("--sigma", type=float, default=0.15)
    p.add_argument("--max-time-h", type=float, default=8.0, help="auto-stop after N hours")
    p.add_argument("--seed", type=int, default=42)
    args = p.parse_args()

    ARCHIVE_DIR.mkdir(parents=True, exist_ok=True)
    WORK_DIR.mkdir(parents=True, exist_ok=True)
    rng = random.Random(args.seed)

    opponents = adversary_zoo()
    print(f"[ralph] adversary zoo: {len(opponents)} bots")
    for o in opponents:
        print(f"  - {o.parent.name}/{o.name}")

    # Seed generation 0 from the bot's current PARAMS
    parent = mut.parent_genome_from_params()
    population: list[dict] = [parent]
    while len(population) < args.population:
        population.append(mut.mutate(parent, sigma=args.sigma, rng=rng))

    t_start = time.time()
    best_ever_avg = -1e9
    champion_genome: dict | None = None

    for gen in range(args.generations):
        if (time.time() - t_start) / 3600.0 > args.max_time_h:
            print(f"[ralph] max time reached, stopping")
            break

        gen_dir = ARCHIVE_DIR / f"gen_{gen:04d}"
        gen_dir.mkdir(parents=True, exist_ok=True)
        seeds_list = [rng.randint(1, 10**9) for _ in range(args.seeds)]

        scored: list[tuple[dict, Fitness, Path]] = []
        for i, genome in enumerate(population):
            name = f"gen{gen:04d}_b{i:02d}"
            entry = mut.materialise(genome, BOT_SRC, WORK_DIR, name)
            t0 = time.time()
            fit = evaluate(entry, opponents, hands=args.hands, seeds=seeds_list)
            dur = time.time() - t0
            scored.append((genome, fit, entry))
            print(f"[gen {gen:04d} b{i:02d}] bb/100={fit.bb_per_100_avg:+.2f} worst={fit.bb_per_100_worst:+.2f} win={fit.win_rate*100:.0f}% avg_ms={fit.avg_decision_ms:.1f} ({dur:.1f}s)")

        # Pareto + champion
        frontier = pareto_frontier(scored)
        frontier_set = {scored.index(f) for f in frontier}
        scored.sort(key=lambda x: -x[1].bb_per_100_avg)
        best = scored[0]
        if best[1].bb_per_100_avg > best_ever_avg:
            best_ever_avg = best[1].bb_per_100_avg
            champion_genome = best[0]
            # Update champion artifact
            champ_dir = ARCHIVE_DIR / "champion"
            if champ_dir.exists():
                shutil.rmtree(champ_dir)
            shutil.copytree(best[2].parent, champ_dir)
            print(f"[ralph] NEW CHAMPION gen={gen} bb/100={best_ever_avg:+.2f}")

        # Persist
        (gen_dir / "population.json").write_text(json.dumps([g for g, _, _ in scored], indent=2))
        (gen_dir / "results.json").write_text(json.dumps([
            {"genome": g, "fitness": asdict(f), "bot_path": str(p)} for g, f, p in scored
        ], indent=2))
        report = render_report(gen, scored, frontier_set, time.time() - t_start)
        (gen_dir / "REPORT.md").write_text(report, encoding="utf-8")

        # Append to PROGRESS.md
        summary = (
            f"## 2026-04-25 — Ralph Loop generation {gen}\n"
            f"- Population: {len(scored)}, Frontier: {len(frontier)}, "
            f"Best bb/100: {scored[0][1].bb_per_100_avg:+.2f} "
            f"(worst {scored[0][1].bb_per_100_worst:+.2f}, win {scored[0][1].win_rate*100:.0f}%)\n"
            f"- Champion bb/100 ever: {best_ever_avg:+.2f}\n"
            f"- Generation took {time.time() - t_start:.0f}s cumulative\n"
        )
        append_progress(summary)

        # Improve
        population = next_generation(frontier, args.population, rng)


if __name__ == "__main__":
    main()
