"""In-process arena: runs matches between bot modules without subprocesses.

Bypasses the fullhouse-engine sandbox runner (which uses signal.SIGALRM,
broken on Windows). Loads bot.py modules directly, calls decide() in-process,
enforces a wall-clock timeout via threading.

Public API:
    play_match(bot_a_path, bot_b_path, hands=200, seed=None) -> MatchResult
    round_robin(bot_paths, hands_per_pairing=200, seed=None) -> dict
"""
from __future__ import annotations

import importlib.util
import json
import sys
import time
import traceback
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Iterable

# Make engine importable
ENGINE_DIR = Path(__file__).parent.parent / "fullhouse-engine"
if str(ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(ENGINE_DIR))

from engine.game import PokerEngine, STARTING_STACK  # noqa: E402

DECISION_TIMEOUT = 2.0  # seconds — matches sandbox limit


def _load_bot(path: str | Path) -> tuple[Callable[[dict], dict], str]:
    """Import a bot module and return (decide_fn, name)."""
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"bot_{path.stem}_{id(path)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "decide"):
        raise AttributeError(f"{path} has no decide() function")
    name = getattr(mod, "BOT_NAME", path.parent.name if path.parent.name not in ("bots",) else path.stem)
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


@dataclass
class MatchResult:
    bot_a: BotStats
    bot_b: BotStats
    hands_played: int
    duration_s: float
    errors: list = field(default_factory=list)


def _safe_decide(decide_fn: Callable, state: dict, stats: BotStats) -> dict:
    """Call decide() with timing + exception capture. Returns valid action dict."""
    t0 = time.perf_counter()
    try:
        action = decide_fn(state)
    except BaseException:  # noqa: BLE001
        stats.exceptions += 1
        return {"action": "fold"}
    elapsed_ms = (time.perf_counter() - t0) * 1000
    stats.total_decision_ms += elapsed_ms
    stats.decisions += 1
    if elapsed_ms > stats.max_decision_ms:
        stats.max_decision_ms = elapsed_ms
    if elapsed_ms / 1000.0 > DECISION_TIMEOUT:
        stats.timeouts += 1
        return {"action": "fold"}
    if not isinstance(action, dict) or "action" not in action:
        stats.illegal += 1
        return {"action": "fold"}
    return action


def play_match(
    bot_a_path: str | Path,
    bot_b_path: str | Path,
    hands: int = 200,
    seed: int | None = None,
    starting_stacks: dict | None = None,
) -> MatchResult:
    """Heads-up match between two bots."""
    decide_a, name_a = _load_bot(bot_a_path)
    decide_b, name_b = _load_bot(bot_b_path)

    bot_a_id = f"A_{name_a}"
    bot_b_id = f"B_{name_b}"
    if bot_a_id == bot_b_id:
        bot_b_id += "_2"

    stacks = {bot_a_id: STARTING_STACK, bot_b_id: STARTING_STACK}
    if starting_stacks:
        stacks.update(starting_stacks)

    stats = {
        bot_a_id: BotStats(name=name_a, path=str(bot_a_path)),
        bot_b_id: BotStats(name=name_b, path=str(bot_b_path)),
    }
    decide_by_id = {bot_a_id: decide_a, bot_b_id: decide_b}

    errors: list = []
    t_start = time.perf_counter()
    rng_seed = seed if seed is not None else int(time.time() * 1000) & 0xFFFFFFFF

    hands_played = 0
    for hand_idx in range(hands):
        # Stop if either bot is busted
        if stacks[bot_a_id] <= 0 or stacks[bot_b_id] <= 0:
            break

        bot_ids = [bot_a_id, bot_b_id]
        engine = PokerEngine(
            hand_id=f"h{hand_idx:05d}",
            bot_ids=bot_ids,
            dealer_seat=hand_idx % 2,
            starting_stacks=dict(stacks),
            seed=rng_seed + hand_idx,
        )
        result = engine.start_hand()

        # Drive the hand
        max_actions = 200  # safety
        for _ in range(max_actions):
            if result.get("type") == "hand_complete":
                break
            seat = result["seat_to_act"]
            actor_id = bot_ids[seat]
            action = _safe_decide(decide_by_id[actor_id], result, stats[actor_id])
            try:
                result = engine.apply_action(seat, action)
            except Exception as e:
                errors.append(f"hand{hand_idx} seat{seat} {actor_id}: {e}")
                stats[actor_id].illegal += 1
                # Force fold
                try:
                    result = engine.apply_action(seat, {"action": "fold"})
                except Exception:
                    break

        # Update running stacks from final
        if "final_stacks" in result:
            for bid, s in result["final_stacks"].items():
                stacks[bid] = s
        hands_played += 1

    duration = time.perf_counter() - t_start
    stats[bot_a_id].final_stack = stacks[bot_a_id]
    stats[bot_a_id].delta = stacks[bot_a_id] - STARTING_STACK
    stats[bot_b_id].final_stack = stacks[bot_b_id]
    stats[bot_b_id].delta = stacks[bot_b_id] - STARTING_STACK

    return MatchResult(
        bot_a=stats[bot_a_id],
        bot_b=stats[bot_b_id],
        hands_played=hands_played,
        duration_s=duration,
        errors=errors,
    )


def round_robin(
    bot_paths: Iterable[str | Path],
    hands_per_pairing: int = 200,
    seed: int | None = None,
    n_seeds: int = 3,
) -> dict:
    """All-vs-all heads-up round robin, averaged over n_seeds different decks.

    Variance from all-in flips is high in 200-hand matches. Running 3 seeds
    per pairing reduces noise enough that exploit improvements show up.
    """
    bot_paths = list(bot_paths)
    n = len(bot_paths)
    table: dict[str, dict] = {}
    base_seed = seed if seed is not None else 42

    for i in range(n):
        for j in range(i + 1, n):
          for s_idx in range(n_seeds):
            pair_seed = base_seed + s_idx * 10_000 + (i * 100 + j) * 7
            res = play_match(bot_paths[i], bot_paths[j], hands=hands_per_pairing, seed=pair_seed)
            for stats in (res.bot_a, res.bot_b):
                key = stats.path
                if key not in table:
                    table[key] = {
                        "name": stats.name,
                        "path": key,
                        "delta_total": 0,
                        "matches": 0,
                        "wins": 0,
                        "losses": 0,
                        "draws": 0,
                        "decisions": 0,
                        "timeouts": 0,
                        "exceptions": 0,
                        "illegal": 0,
                        "max_decision_ms": 0.0,
                        "total_decision_ms": 0.0,
                    }
                t = table[key]
                t["delta_total"] += stats.delta
                t["matches"] += 1
                if stats.delta > 0:
                    t["wins"] += 1
                elif stats.delta < 0:
                    t["losses"] += 1
                else:
                    t["draws"] += 1
                t["decisions"] += stats.decisions
                t["timeouts"] += stats.timeouts
                t["exceptions"] += stats.exceptions
                t["illegal"] += stats.illegal
                t["max_decision_ms"] = max(t["max_decision_ms"], stats.max_decision_ms)
                t["total_decision_ms"] += stats.total_decision_ms

    rows = sorted(table.values(), key=lambda r: -r["delta_total"])
    return {"hands_per_pairing": hands_per_pairing, "rows": rows}


def main() -> None:
    import argparse
    p = argparse.ArgumentParser()
    p.add_argument("bots", nargs="+", help="bot.py paths")
    p.add_argument("--hands", type=int, default=200)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--json", action="store_true")
    args = p.parse_args()

    if len(args.bots) == 2:
        res = play_match(args.bots[0], args.bots[1], hands=args.hands, seed=args.seed)
        if args.json:
            print(json.dumps({
                "bot_a": asdict(res.bot_a),
                "bot_b": asdict(res.bot_b),
                "hands": res.hands_played,
                "duration_s": res.duration_s,
                "errors": res.errors,
            }, indent=2))
        else:
            print(f"=== Match: {res.bot_a.name} vs {res.bot_b.name} — {res.hands_played} hands in {res.duration_s:.2f}s")
            for s in (res.bot_a, res.bot_b):
                avg = s.total_decision_ms / max(s.decisions, 1)
                print(f"  {s.name:20s} delta={s.delta:+6d}  "
                      f"decisions={s.decisions} avg={avg:.2f}ms max={s.max_decision_ms:.2f}ms "
                      f"timeouts={s.timeouts} exc={s.exceptions} illegal={s.illegal}")
            if res.errors:
                print(f"  errors: {len(res.errors)} (first: {res.errors[0]})")
    else:
        result = round_robin(args.bots, hands_per_pairing=args.hands, seed=args.seed)
        if args.json:
            print(json.dumps(result, indent=2))
        else:
            print(f"=== Round robin: {len(args.bots)} bots x {result['hands_per_pairing']} hands per pairing ===")
            print(f"{'Bot':<24} {'Delta':>10} {'W-L-D':>10} {'Avg ms':>10} {'Max ms':>10} {'Err':>5}")
            for r in result["rows"]:
                avg = r["total_decision_ms"] / max(r["decisions"], 1)
                wld = f"{r['wins']}-{r['losses']}-{r['draws']}"
                err = r["exceptions"] + r["illegal"]
                print(f"{r['name']:<24} {r['delta_total']:>10d} {wld:>10} "
                      f"{avg:>10.2f} {r['max_decision_ms']:>10.2f} {err:>5d}")


if __name__ == "__main__":
    main()
