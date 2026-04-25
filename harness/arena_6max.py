"""6-max arena: drive a single table of 6 bots through N hands.

Unlike harness/arena.py (which is HU-only), this runs proper 6-max with
seat rotation each hand. Used to validate bot2 in tournament-realistic
conditions before any further development.

Usage:
  python harness/arena_6max.py bot2/bot.py \\
    fullhouse-engine/bots/shark/bot.py \\
    fullhouse-engine/bots/aggressor/bot.py \\
    fullhouse-engine/bots/mathematician/bot.py \\
    fullhouse-engine/bots/template/bot.py \\
    fullhouse-engine/bots/ref_bot_2/bot.py \\
    --hands 200 --seed 42

The first bot is the "subject" (we report detailed stats on it).
"""
from __future__ import annotations

import argparse
import importlib.util
import sys
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK


def _load_bot(path: str | Path) -> tuple[Callable[[dict], dict], str]:
    """Load a bot.py file and return (decide_fn, name)."""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"bot_{path.stem}_{id(path)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "decide"):
        raise AttributeError(f"{path} has no decide() function")
    name = getattr(mod, "BOT_NAME", path.parent.name or path.stem)
    return mod.decide, name


@dataclass
class BotStats:
    name: str
    path: str
    final_stack: int = STARTING_STACK
    delta: int = 0
    decisions: int = 0
    timeouts: int = 0
    exceptions: int = 0
    illegal: int = 0
    total_decision_ms: float = 0.0
    max_decision_ms: float = 0.0
    hands_played: int = 0
    hands_won: int = 0


@dataclass
class TableResult:
    stats: dict[str, BotStats]
    hands_played: int
    duration_s: float
    errors: list = field(default_factory=list)


def _safe_decide(decide_fn: Callable, state: dict, stats: BotStats, timeout_s: float = 2.0) -> dict:
    """Run decide() with timing + exception capture."""
    t0 = time.perf_counter()
    try:
        action = decide_fn(state)
    except BaseException:
        stats.exceptions += 1
        return {"action": "fold"}
    elapsed_ms = (time.perf_counter() - t0) * 1000
    stats.total_decision_ms += elapsed_ms
    stats.decisions += 1
    if elapsed_ms > stats.max_decision_ms:
        stats.max_decision_ms = elapsed_ms
    if elapsed_ms / 1000.0 > timeout_s:
        stats.timeouts += 1
        return {"action": "fold"}
    if not isinstance(action, dict) or "action" not in action:
        stats.illegal += 1
        return {"action": "fold"}
    return action


def play_6max_table(
    bot_paths: list[str | Path],
    hands: int = 200,
    seed: int | None = None,
    verbose: bool = False,
) -> TableResult:
    """Run a 6-max table of N hands.

    bot_paths: list of 2-9 bot.py paths (engine supports 2-9)
    hands: hands to play
    seed: deterministic seed for engine. None = random.
    """
    n = len(bot_paths)
    assert 2 <= n <= 9, f"Need 2-9 bots, got {n}"

    decides = []
    names = []
    for p in bot_paths:
        d, name = _load_bot(p)
        decides.append(d)
        names.append(name)

    # Disambiguate duplicate names
    seen = {}
    bot_ids = []
    for name in names:
        if name in seen:
            seen[name] += 1
            bot_ids.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 1
            bot_ids.append(name)

    decide_by_id = dict(zip(bot_ids, decides))
    paths_by_id = dict(zip(bot_ids, [str(p) for p in bot_paths]))

    stats = {bid: BotStats(name=name, path=paths_by_id[bid]) for bid, name in zip(bot_ids, names)}
    stacks = {bid: STARTING_STACK for bid in bot_ids}

    errors: list = []
    t_start = time.perf_counter()
    rng_seed = seed if seed is not None else int(time.time() * 1000) & 0xFFFFFFFF
    hands_played = 0
    dealer = 0

    for hand_idx in range(hands):
        # Drop busted bots
        alive = [bid for bid in bot_ids if stacks[bid] > 0]
        if len(alive) < 2:
            break

        engine = PokerEngine(
            hand_id=f"h{hand_idx:05d}",
            bot_ids=alive,
            dealer_seat=dealer % len(alive),
            starting_stacks={bid: stacks[bid] for bid in alive},
            seed=rng_seed + hand_idx,
        )
        result = engine.start_hand()

        max_actions = 500  # safety
        for _ in range(max_actions):
            if result.get("type") == "hand_complete":
                break
            seat = result["seat_to_act"]
            actor_id = alive[seat]
            action = _safe_decide(decide_by_id[actor_id], result, stats[actor_id])
            try:
                result = engine.apply_action(seat, action)
            except Exception as e:
                errors.append(f"hand{hand_idx} seat{seat} {actor_id}: {e}")
                stats[actor_id].illegal += 1
                try:
                    result = engine.apply_action(seat, {"action": "fold"})
                except Exception:
                    break

        # Update running stacks
        if "final_stacks" in result:
            for bid, s in result["final_stacks"].items():
                stacks[bid] = s
            for bid in alive:
                stats[bid].hands_played += 1
            for w in result.get("winners", []):
                stats[w["bot_id"]].hands_won += 1

        if verbose and hand_idx % 25 == 0 and hand_idx > 0:
            _print_running_stacks(hand_idx, stacks, stats)

        hands_played += 1
        dealer += 1

    duration = time.perf_counter() - t_start
    for bid in bot_ids:
        stats[bid].final_stack = stacks[bid]
        stats[bid].delta = stacks[bid] - STARTING_STACK

    return TableResult(stats=stats, hands_played=hands_played, duration_s=duration, errors=errors)


def _print_running_stacks(hand_idx: int, stacks: dict, stats: dict):
    print(f"\n--- after hand {hand_idx} ---", file=sys.stderr)
    for bid, s in sorted(stacks.items(), key=lambda x: -x[1]):
        print(f"  {bid:25s} stack={s:>7,} won={stats[bid].hands_won:>3}", file=sys.stderr)


def print_result(result: TableResult, subject_id: str | None = None):
    print(f"\n=== 6-max table result — {result.hands_played} hands in {result.duration_s:.2f}s ===")
    print(f"{'Bot':<25} {'Final Stack':>12} {'Delta':>10} {'Hands Won':>10} {'Avg ms':>8} {'Max ms':>8} {'Err':>5}")
    print("-" * 90)

    sorted_bots = sorted(result.stats.items(), key=lambda x: -x[1].delta)
    for bid, s in sorted_bots:
        avg = s.total_decision_ms / max(s.decisions, 1)
        err = s.exceptions + s.illegal + s.timeouts
        marker = " <-- subject" if subject_id and bid == subject_id else ""
        print(f"{bid:<25} {s.final_stack:>12,} {s.delta:>+10,} {s.hands_won:>10} "
              f"{avg:>8.2f} {s.max_decision_ms:>8.2f} {err:>5}{marker}")

    if result.errors:
        print(f"\nErrors: {len(result.errors)}")
        for e in result.errors[:5]:
            print(f"  {e}")


def main():
    parser = argparse.ArgumentParser(description="Run a 6-max poker table")
    parser.add_argument("bots", nargs="+", help="Paths to bot.py files (2-9 bots)")
    parser.add_argument("--hands", type=int, default=200)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()

    result = play_6max_table(args.bots, hands=args.hands, seed=args.seed, verbose=args.verbose)
    # Subject = the first bot
    first_path = Path(args.bots[0]).resolve()
    subject_id = None
    for bid, s in result.stats.items():
        if s.path == str(first_path):
            subject_id = bid
            break
    print_result(result, subject_id=subject_id)


if __name__ == "__main__":
    main()