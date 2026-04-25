"""Local sim viewer — runs the engine demo with our in-process arena.

The fullhouse-engine demo.py uses sandbox.match.run_match which spawns
subprocess bots (broken on Windows due to signal.SIGALRM).

This script monkey-patches run_match to drive matches in-process via our
arena, then loads demo.py with our bot in the lineup.

Usage:
    python harness/sim_server.py
Open http://localhost:5001
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
ENGINE_DIR = ROOT / "fullhouse-engine"
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ENGINE_DIR))

from engine.game import PokerEngine, STARTING_STACK  # noqa: E402

# --- in-process run_match shim ---------------------------------------------
import importlib.util


def _load_decide(path: str):
    spec = importlib.util.spec_from_file_location(f"sim_bot_{abs(hash(path))}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.decide


def in_process_run_match(match_id, bot_paths, n_hands=200, verbose=False, seed=None):
    """Drop-in replacement for sandbox.match.run_match using in-process bots."""
    bot_ids = list(bot_paths.keys())
    n = len(bot_ids)
    decides = {bid: _load_decide(path) for bid, path in bot_paths.items()}
    stacks = {bid: STARTING_STACK for bid in bot_ids}
    hand_log = []
    dealer = 0
    start_ts = time.time()
    bot_errors: dict = {bid: [] for bid in bot_ids}

    for hand_num in range(n_hands):
        alive = [bid for bid in bot_ids if stacks[bid] > 0]
        if len(alive) < 2:
            break
        hand_id = f"{match_id}_h{hand_num:04d}"
        hand_seed = (seed * 1000003 + hand_num) if seed is not None else None
        engine = PokerEngine(
            hand_id=hand_id,
            bot_ids=alive,
            dealer_seat=dealer % len(alive),
            starting_stacks={bid: stacks[bid] for bid in alive},
            seed=hand_seed,
        )
        state = engine.start_hand()
        actions: list = []
        steps = 0
        while state.get("type") == "action_request":
            steps += 1
            if steps > 400:
                break
            seat = state["seat_to_act"]
            bot_id = alive[seat]
            try:
                t0 = time.perf_counter()
                action = decides[bot_id](state)
                dt_ms = (time.perf_counter() - t0) * 1000
                if dt_ms > 2000:
                    action = {"action": "fold", "error": "timeout"}
                    bot_errors[bot_id].append("timeout")
            except Exception as e:
                action = {"action": "fold", "error": "exception"}
                bot_errors[bot_id].append(f"exc: {e!r}"[:120])
            if not isinstance(action, dict) or "action" not in action:
                action = {"action": "fold", "error": "invalid"}
                bot_errors[bot_id].append("invalid_return")
            try:
                state = engine.apply_action(seat, action)
            except Exception as e:
                bot_errors[bot_id].append(f"apply: {e!r}"[:120])
                try:
                    state = engine.apply_action(seat, {"action": "fold"})
                except Exception:
                    break
            actions.append({"seat": seat, "bot_id": bot_id, **action})

        # Build hand record matching the original engine's shape
        result_payload = {
            "type": "hand_complete",
            "hand_id": hand_id,
            "final_stacks": state.get("final_stacks", {bid: stacks[bid] for bid in alive}),
            "winners": state.get("winners", []),
            "showdown": state.get("showdown", False),
            "events": state.get("events", []),
            "action_log": state.get("action_log", []),
            "community_cards": state.get("community_cards", []),
        }
        hand_log.append({"hand_num": hand_num, "hand_id": hand_id, **result_payload})
        for bid, s in result_payload["final_stacks"].items():
            stacks[bid] = s
        dealer += 1

    return {
        "match_id":   match_id,
        "bot_ids":    bot_ids,
        "n_hands":    len(hand_log),
        "duration_s": round(time.time() - start_ts, 2),
        "final_stacks": stacks,
        "chip_delta": {bid: stacks[bid] - STARTING_STACK for bid in bot_ids},
        "bot_errors": bot_errors,
        "hands":      hand_log,
    }


# Monkey-patch the engine sandbox to use our in-process driver before demo.py imports
import sandbox.match as _smatch  # noqa: E402
_smatch.run_match = in_process_run_match


# --- launch demo --------------------------------------------------------------
import demo as _demo  # noqa: E402

# Inject our bots into the lineup
_demo.BOT_PATHS = {
    "RexFold-Champion":   str((ROOT / "harness" / "archive" / "champion" / "bot.py").resolve()) if (ROOT / "harness" / "archive" / "champion" / "bot.py").exists() else str((ROOT / "bot" / "bot.py").resolve()),
    "RexFold-v1":         str((ROOT / "bot" / "bot.py").resolve()),
    "The Aggressor":      str(ENGINE_DIR / "bots" / "aggressor" / "bot.py"),
    "The Mathematician":  str(ENGINE_DIR / "bots" / "mathematician" / "bot.py"),
    "The Shark":          str(ENGINE_DIR / "bots" / "shark" / "bot.py"),
    "Pot-Odds-B":         str(ENGINE_DIR / "bots" / "ref_bot_2" / "bot.py"),
}

print("=" * 60)
print("  SIM SERVER — patched in-process driver")
print(f"  Bots in lineup: {list(_demo.BOT_PATHS.keys())}")
print("  Open: http://localhost:5001")
print("=" * 60)

if __name__ == "__main__":
    _demo.app.run(host="127.0.0.1", port=5001, debug=False, use_reloader=False)
