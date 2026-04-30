"""Run a 6-max match and capture per-hand summaries.

Each hand's record contains:
  - hand_idx, dealer, n_active
  - subject's seat, hole cards, position label
  - winner(s) of the hand and how much they won
  - subject's chip delta on this hand (start_stack - end_stack)
  - all engine events for the hand (so we can replay decisions later)
"""
from __future__ import annotations

import importlib.util
import sys
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable

ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "fullhouse-engine"))

from engine.game import PokerEngine, STARTING_STACK


def _load_bot(path: str | Path) -> tuple[Callable[[dict], dict], str]:
    path = Path(path).resolve()
    spec = importlib.util.spec_from_file_location(f"bot_{path.stem}_{id(path)}", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not hasattr(mod, "decide"):
        raise AttributeError(f"{path} has no decide() function")
    reset = getattr(mod, "reset_match_state", None)
    if callable(reset):
        reset()
    name = getattr(mod, "BOT_NAME", path.parent.name or path.stem)
    return mod.decide, name


_POSITION_TABLE = {
    2: ["SB", "BB"],
    3: ["BTN", "SB", "BB"],
    4: ["BTN", "SB", "BB", "CO"],
    5: ["BTN", "SB", "BB", "UTG", "CO"],
    6: ["BTN", "SB", "BB", "UTG", "MP", "CO"],
}


@dataclass
class HandRecord:
    hand_idx: int
    dealer_id: str
    n_active: int
    subject_id: str
    subject_seat: int
    subject_position: str
    subject_hole: list[str]
    subject_stack_before: int
    subject_stack_after: int
    subject_delta: int
    pot_total: int
    winners: list[dict]                 # [{bot_id, amount, ...}, ...]
    saw_flop: bool
    saw_showdown: bool
    final_board: list[str]
    actions: list[dict] = field(default_factory=list)  # raw action_log


@dataclass
class MatchLog:
    bot_paths: list[str]
    bot_ids: list[str]
    subject_id: str
    seed: int
    hands: list[HandRecord] = field(default_factory=list)
    final_stacks: dict[str, int] = field(default_factory=dict)
    duration_s: float = 0.0
    errors: list[str] = field(default_factory=list)

def _subject_folded_preflop(action_log: list[dict], subject_seat: int) -> bool:
    """True if subject folded before any non-blind/fold action made the action
    advance past preflop.

    We approximate "preflop" as: actions before the action_log contains any
    action by a seat whose previous action was a non-fold/non-blind action.
    Simpler heuristic: subject folded AND total non-blind voluntary actions
    in the log is small enough that no flop bet has been placed.

    Cleanest approach: use the existing tag_streets utility.
    """
    from bot2.util.street import tag_streets
    n_players_seen = len({a.get("seat") for a in action_log if a.get("seat") is not None})
    tagged = tag_streets(action_log, n_players=max(n_players_seen, 2))
    for entry in tagged:
        if entry.get("seat") == subject_seat and entry.get("action") == "fold":
            return entry.get("street") == "preflop"
    return False


def play_logged_match(
    bot_paths: list[str | Path],
    subject_index: int = 0,
    hands: int = 200,
    seed: int = 42,
) -> MatchLog:
    """Run a 6-max match, capturing per-hand summaries.

    subject_index: which bot in bot_paths to record detailed info for (default 0).
    """
    n = len(bot_paths)
    assert 2 <= n <= 9

    decides = []
    names = []
    for p in bot_paths:
        d, name = _load_bot(p)
        decides.append(d)
        names.append(name)

    # Disambiguate names
    seen: dict[str, int] = {}
    bot_ids: list[str] = []
    for name in names:
        if name in seen:
            seen[name] += 1
            bot_ids.append(f"{name}_{seen[name]}")
        else:
            seen[name] = 1
            bot_ids.append(name)

    decide_by_id = dict(zip(bot_ids, decides))
    subject_id = bot_ids[subject_index]
    stacks = {bid: STARTING_STACK for bid in bot_ids}

    log = MatchLog(
        bot_paths=[str(p) for p in bot_paths],
        bot_ids=bot_ids,
        subject_id=subject_id,
        seed=seed,
    )

    import random as _global_random
    _global_random.seed(seed)
    t_start = time.perf_counter()
    dealer = 0
    for hand_idx in range(hands):
        alive = [bid for bid in bot_ids if stacks[bid] > 0]
        if len(alive) < 2:
            break
        if subject_id not in alive:
            break  # subject busted, no more recording

        engine = PokerEngine(
            hand_id=f"h{hand_idx:05d}",
            bot_ids=alive,
            dealer_seat=dealer % len(alive),
            starting_stacks={bid: stacks[bid] for bid in alive},
            seed=seed + hand_idx,
        )
        state = engine.start_hand()
        n_active = len(alive)
        subject_seat = alive.index(subject_id)
        subject_hole = [str(c) for c in engine.players[subject_seat].hole_cards]
        rel = (subject_seat - (dealer % n_active)) % n_active
        pos_table = _POSITION_TABLE.get(n_active, ["?"] * n_active)
        subject_position = pos_table[rel] if rel < len(pos_table) else "?"
        subject_stack_before = stacks[subject_id]
        dealer_id = alive[dealer % n_active]

        steps = 0
        while state.get("type") == "action_request" and steps < 500:
            seat = state["seat_to_act"]
            actor_id = alive[seat]
            try:
                action = decide_by_id[actor_id](state)
            except Exception as e:
                log.errors.append(f"hand{hand_idx} seat{seat} {actor_id}: {e}")
                action = {"action": "fold"}
            try:
                state = engine.apply_action(seat, action)
            except Exception as e:
                log.errors.append(f"hand{hand_idx} apply seat{seat} {actor_id}: {e}")
                try:
                    state = engine.apply_action(seat, {"action": "fold"})
                except Exception:
                    break
            steps += 1

        # Compute hand summary
        final_stacks = state.get("final_stacks", {bid: stacks[bid] for bid in alive})
        for bid, s in final_stacks.items():
            stacks[bid] = s
        subject_stack_after = stacks[subject_id]

        action_log = state.get("action_log", [])
        # Detect flop / showdown from action_log content
        # Engine emits community cards in event log but we use action_log
        # for now since it's always present; saw_flop is "did betting reach
        # the flop street?" which we can detect from len(community) at end
        final_board = state.get("community_cards", [])
        saw_flop = len(final_board) >= 3 and not _subject_folded_preflop(action_log, subject_seat)
        # Detect if the subject was actually at showdown.
        # A "showdown" only counts if (a) the hand reached showdown AND (b) the
        # subject didn't fold. Engine emits revealed_cards / final_board for hands
        # where other players reached showdown even if subject folded; we filter
        # those out.
        hand_reached_showdown = (
            state.get("showdown", False)
            or len(state.get("revealed_cards", {})) > 0
            or len(final_board) >= 5
        )
        subject_folded = any(
            a.get("seat") == subject_seat and a.get("action") == "fold"
            for a in action_log
        )
        saw_showdown = hand_reached_showdown and not subject_folded

        record = HandRecord(
            hand_idx=hand_idx,
            dealer_id=dealer_id,
            n_active=n_active,
            subject_id=subject_id,
            subject_seat=subject_seat,
            subject_position=subject_position,
            subject_hole=subject_hole,
            subject_stack_before=subject_stack_before,
            subject_stack_after=subject_stack_after,
            subject_delta=subject_stack_after - subject_stack_before,
            pot_total=state.get("pot", 0),
            winners=state.get("winners", []),
            saw_flop=saw_flop,
            saw_showdown=saw_showdown,
            final_board=final_board,
            actions=action_log,
        )
        log.hands.append(record)
        dealer += 1

    log.final_stacks = stacks
    log.duration_s = time.perf_counter() - t_start
    return log
