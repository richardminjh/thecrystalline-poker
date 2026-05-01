"""Stateful Fullhouse-to-G5Gym bridge.

The original G5 public API is stateful: callers create a game, start a hand,
feed observed actions, then ask `calculateHeroAction` when G5's hero is to act.
Fullhouse gives each bot a stateless-looking `decide(game_state)` callback, so
this bridge keeps the G5 hand state synchronized across callbacks.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
import os
import sys
import uuid

RUNTIME_ENV = "G5_RUNTIME_DIR"
DEFAULT_RUNTIME = Path("/tmp/poker-src-faithful/g5-runtime")
BIG_BLIND = 100


@dataclass
class _HandMirror:
    hand_id: str | None = None
    game_name: str | None = None
    hero_seat: int = 0
    button_seat: int = 0
    action_index: int = 0
    board_len: int = 0
    street_bets: dict[int, int] = field(default_factory=dict)


class G5Bridge:
    def __init__(self, runtime_dir: str | os.PathLike[str] | None = None):
        self.runtime_dir = Path(runtime_dir or os.environ.get(RUNTIME_ENV, DEFAULT_RUNTIME))
        self._api = None
        self._ListInt32 = None
        self._hand = _HandMirror()

    def decide(self, state: dict) -> dict:
        self._ensure_api(state)
        self._sync(state)
        decision = self._api.calculateHeroAction(self._hand.game_name)
        return self._to_fullhouse_action(decision, state)

    def _ensure_api(self, state: dict) -> None:
        if self._api is not None:
            return

        dll = self.runtime_dir / "G5Gym.dll"
        if not dll.exists():
            raise RuntimeError(
                f"G5 runtime not found at {self.runtime_dir}. "
                "Run harness/high_fidelity_bots/source_faithful/g5/build_g5_runtime.py first."
            )

        dotnet_root = Path("/opt/homebrew/opt/dotnet/libexec")
        if "DOTNET_ROOT" not in os.environ and dotnet_root.exists():
            os.environ["DOTNET_ROOT"] = str(dotnet_root)

        # Python.NET resolves AddReference by name from sys.path/current working
        # directory more reliably than by absolute path on macOS. Restore the
        # previous cwd so in-process harnesses can keep using relative bot paths.
        previous_cwd = Path.cwd()
        sys.path.insert(0, str(self.runtime_dir))
        os.chdir(self.runtime_dir)

        from pythonnet import load

        load("coreclr")
        import clr

        clr.AddReference("System")
        clr.AddReference("G5Gym")

        from G5Gym import PythonAPI
        from System import Console, Int32
        from System.IO import TextWriter
        from System.Collections.Generic import List
        os.chdir(previous_cwd)

        # G5 writes verbose diagnostics to Console.Out; Fullhouse expects bot
        # stdout to contain only one JSON action per line.
        Console.SetOut(TextWriter.Null)

        players = state.get("players") or []
        n_players = max(2, min(6, len(players) or 6))
        self._api = PythonAPI(n_players, 15)
        self._ListInt32 = List[Int32]

    def _sync(self, state: dict) -> None:
        hand_id = str(state.get("hand_id", "unknown"))
        if hand_id != self._hand.hand_id:
            self._start_hand(state, hand_id)
            return

        self._advance_board_if_needed(state)
        self._replay_new_actions(state)

    def _start_hand(self, state: dict, hand_id: str) -> None:
        players = state.get("players") or []
        n_players = max(2, min(6, len(players) or 6))
        hero = int(state.get("seat_to_act", 0))
        button = _infer_button(state, n_players)
        stacks = _starting_stacks(state, n_players)
        names = [f"P{i}" for i in range(n_players)]

        game_name = f"g5_{uuid.uuid4().hex}"
        self._api.createGame(game_name, names, stacks, hero, button, BIG_BLIND, False, 4)
        self._api.startNewHand(game_name, button, self._ListInt32())
        cards = list(state.get("your_cards") or [])
        if len(cards) == 2:
            self._api.dealHoleCards(game_name, _g5_card(cards[0]), _g5_card(cards[1]))

        self._hand = _HandMirror(
            hand_id=hand_id,
            game_name=game_name,
            hero_seat=hero,
            button_seat=button,
            action_index=0,
            board_len=0,
            street_bets={i: 0 for i in range(n_players)},
        )
        self._replay_new_actions(state)
        self._advance_board_if_needed(state)

    def _advance_board_if_needed(self, state: dict) -> None:
        board = [_g5_card(c) for c in list(state.get("community_cards") or [])]
        if len(board) == self._hand.board_len:
            return
        if self._hand.board_len == 0 and len(board) >= 3:
            self._api.goToFlop(self._hand.game_name, board[0], board[1], board[2])
            self._hand.board_len = 3
            self._hand.street_bets = {}
        if self._hand.board_len == 3 and len(board) >= 4:
            self._api.goToTurn(self._hand.game_name, board[3])
            self._hand.board_len = 4
            self._hand.street_bets = {}
        if self._hand.board_len == 4 and len(board) >= 5:
            self._api.goToRiver(self._hand.game_name, board[4])
            self._hand.board_len = 5
            self._hand.street_bets = {}

    def _replay_new_actions(self, state: dict) -> None:
        actions = list(state.get("action_log") or [])
        start = self._hand.action_index
        if start == 0:
            start = _skip_blinds(actions)
        for action in actions[start:]:
            self._apply_action(action)
        self._hand.action_index = len(actions)

    def _apply_action(self, action: dict) -> None:
        seat = int(action.get("seat", -1))
        name = str(action.get("action", ""))
        if seat < 0 or name in {"small_blind", "big_blind"}:
            return

        if name == "fold":
            self._api.playerFolds(self._hand.game_name)
            return
        if name in {"check", "call"}:
            self._api.playerCheckCalls(self._hand.game_name)
            if name == "call":
                self._hand.street_bets[seat] = self._hand.street_bets.get(seat, 0) + int(action.get("amount") or 0)
            return
        if name in {"raise", "all_in"}:
            total = int(action.get("amount") or 0)
            previous = self._hand.street_bets.get(seat, 0)
            by_amount = max(0, total - previous)
            if by_amount <= 0:
                self._api.playerCheckCalls(self._hand.game_name)
            else:
                self._api.playerBetRaisesBy(self._hand.game_name, by_amount)
            self._hand.street_bets[seat] = max(total, previous + by_amount)

    def _to_fullhouse_action(self, decision, state: dict) -> dict:
        action_type = str(decision.actionType)
        by_amount = int(decision.byAmount)
        if action_type == "Fold":
            return {"action": "check"} if state.get("can_check") else {"action": "fold"}
        if action_type == "Check":
            return {"action": "check"} if state.get("can_check") else {"action": "call"}
        if action_type == "Call":
            return {"action": "check"} if state.get("can_check") else {"action": "call"}
        if action_type == "AllIn":
            return {"action": "all_in"}
        if action_type in {"Bet", "Raise"}:
            current = int(state.get("your_bet_this_street") or 0)
            target = current + max(by_amount, 0)
            target = max(target, int(state.get("min_raise_to") or 0))
            max_total = current + int(state.get("your_stack") or 0)
            if target >= max_total:
                return {"action": "all_in"}
            return {"action": "raise", "amount": target}
        return {"action": "check"} if state.get("can_check") else {"action": "fold"}


def _infer_button(state: dict, n_players: int) -> int:
    blinds = list(state.get("action_log") or [])[:2]
    sb = next((a.get("seat") for a in blinds if a.get("action") == "small_blind"), None)
    if sb is None:
        return 0
    sb = int(sb)
    if n_players == 2:
        return sb
    return (sb - 1) % n_players


def _starting_stacks(state: dict, n_players: int) -> list[int]:
    players = state.get("players") or []
    stacks = [10_000 for _ in range(n_players)]
    for p in players[:n_players]:
        seat = int(p.get("seat", 0))
        invested = int(p.get("bet_this_street") or 0)
        stack = int(p.get("stack") or 0)
        if 0 <= seat < n_players:
            stacks[seat] = stack + invested
    return stacks


def _skip_blinds(actions: list[dict]) -> int:
    i = 0
    while i < len(actions) and actions[i].get("action") in {"small_blind", "big_blind"}:
        i += 1
    return i


def _g5_card(card: str) -> str:
    if not card:
        return card
    return card[0].upper() + card[1].lower()
