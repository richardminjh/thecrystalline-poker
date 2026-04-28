"""Sandbox compliance + smoke tests for bot2. Runs without pytest."""
from __future__ import annotations

import importlib
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
BOT_DIR = ROOT / "bot2"
BOT_MODULE = "bot2.decide"

FAILED = []


def assertx(cond: bool, msg: str) -> None:
    if not cond:
        FAILED.append(msg)
        print(f"  FAIL: {msg}")
    else:
        print(f"  ok: {msg}")


def test_no_network_calls():
    print("[compliance] no network calls")
    forbidden = ["requests", "urllib", "socket.socket", "http.client", "aiohttp", "websocket"]
    for py in BOT_DIR.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        # Strip comments
        for line in text.splitlines():
            if line.lstrip().startswith("#"):
                continue
            for f in forbidden:
                if f in line:
                    assertx(False, f"{py.name} contains '{f}': {line.strip()}")
    assertx(True, "no forbidden network imports found")


def test_no_runtime_file_io():
    print("[compliance] no runtime file I/O")
    for py in BOT_DIR.rglob("*.py"):
        text = py.read_text(encoding="utf-8")
        for line in text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                continue
            # Allowed: import os, sys for path manipulation; bot.py uses os.path
            if re.search(r"\bopen\s*\(", line):
                assertx(False, f"{py.name} calls open(): {stripped}")
            if "Path(" in line and ".read" in line:
                assertx(False, f"{py.name} reads via Path: {stripped}")
    assertx(True, "no runtime file I/O detected")


def test_decide_signature():
    print("[compliance] decide() signature")
    import inspect
    decide = importlib.import_module(BOT_MODULE).decide
    sig = inspect.signature(decide)
    params = list(sig.parameters.keys())
    assertx(len(params) == 1, f"decide() must take exactly 1 arg, got {len(params)}")
    assertx(callable(decide), "decide is callable")


def test_decide_returns_valid():
    print("[compliance] decide() returns valid action")
    decide = importlib.import_module(BOT_MODULE).decide
    state = {
        "hand_id": "h1", "street": "preflop", "seat_to_act": 0,
        "pot": 150, "community_cards": [], "current_bet": 100,
        "min_raise_to": 200, "amount_owed": 100, "can_check": False,
        "your_cards": ["As", "Kh"], "your_stack": 9900,
        "your_bet_this_street": 0,
        "players": [
            {"seat": 0, "bot_id": "me", "stack": 9900, "is_active": True, "is_folded": False, "is_all_in": False, "bet_this_street": 0},
            {"seat": 1, "bot_id": "opp", "stack": 9950, "is_active": True, "is_folded": False, "is_all_in": False, "bet_this_street": 50},
        ],
        "action_log": [
            {"seat": 1, "action": "blind", "kind": "small", "amount": 50, "street": "preflop"},
            {"seat": 0, "action": "blind", "kind": "big", "amount": 100, "street": "preflop"},
        ],
    }
    result = decide(state)
    valid_actions = {"fold", "check", "call", "raise", "all_in"}
    assertx(isinstance(result, dict), "decide returned dict")
    assertx("action" in result, "decide result has 'action'")
    assertx(result["action"] in valid_actions, f"action is one of {valid_actions}")


def test_decide_handles_garbage():
    print("[compliance] decide() handles bad state")
    decide = importlib.import_module(BOT_MODULE).decide
    for bad in [{}, {"street": "preflop"}, {"junk": "x"}]:
        try:
            r = decide(bad)
            assertx(isinstance(r, dict) and "action" in r, f"safe fallback for {bad}: {r}")
        except Exception as e:
            assertx(False, f"decide() raised on {bad}: {e}")


def test_latency_budget():
    print("[compliance] decide() latency p99 < 200ms")
    decide = importlib.import_module(BOT_MODULE).decide
    import random
    random.seed(0)
    durations = []
    cards_pool = [r + s for r in "23456789TJQKA" for s in "shdc"]
    for trial in range(80):
        random.shuffle(cards_pool)
        hole = cards_pool[:2]
        community = cards_pool[2:5] if trial % 3 != 0 else []
        state = {
            "hand_id": f"h{trial}", "street": "flop" if community else "preflop",
            "seat_to_act": 0, "pot": 600, "community_cards": community,
            "current_bet": 200, "min_raise_to": 400, "amount_owed": 200,
            "can_check": False, "your_cards": hole, "your_stack": 9000,
            "your_bet_this_street": 0,
            "players": [
                {"seat": 0, "bot_id": "me", "stack": 9000, "is_active": True, "is_folded": False, "is_all_in": False, "bet_this_street": 0},
                {"seat": 1, "bot_id": "opp", "stack": 9000, "is_active": True, "is_folded": False, "is_all_in": False, "bet_this_street": 200},
            ],
            "action_log": [
                {"seat": 1, "action": "raise", "amount": 200, "street": "preflop"},
            ],
        }
        t0 = time.perf_counter()
        decide(state)
        durations.append((time.perf_counter() - t0) * 1000)
    durations.sort()
    p99 = durations[int(len(durations) * 0.99)]
    avg = sum(durations) / len(durations)
    print(f"    avg={avg:.2f}ms  p99={p99:.2f}ms")
    assertx(p99 < 200.0, f"p99 latency {p99:.2f}ms must be < 200ms")
    assertx(p99 < 2000.0, f"p99 latency {p99:.2f}ms must be < 2000ms (sandbox limit)")


def main() -> int:
    test_no_network_calls()
    test_no_runtime_file_io()
    test_decide_signature()
    test_decide_returns_valid()
    test_decide_handles_garbage()
    test_latency_budget()
    print()
    if FAILED:
        print(f"{len(FAILED)} TEST FAILURE(S)")
        for f in FAILED:
            print(f"  - {f}")
        return 1
    print("ALL TESTS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
