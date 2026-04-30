"""Shared helpers for high-fidelity Fullhouse opponent adapters."""
from __future__ import annotations

from dataclasses import dataclass
import random

import eval7

RANKS = "23456789TJQKA"
FULL_DECK = [r + s for r in RANKS for s in "shdc"]


@dataclass(frozen=True)
class FullhouseView:
    state: dict
    hole: list[str]
    board: list[str]
    street: str
    pot: int
    owed: int
    stack: int
    my_in: int
    current_bet: int
    min_raise_to: int
    can_check: bool
    active_players: int
    pressure: int


def view(state: dict) -> FullhouseView:
    players = state.get("players", [])
    active = sum(1 for p in players if not p.get("is_folded") and not p.get("is_all_in")) or len(players) or 2
    street = state.get("street", "preflop")
    pressure = sum(
        1 for action in state.get("action_log", [])
        if action.get("street") == street and action.get("action") in ("raise", "bet", "all_in")
    )
    return FullhouseView(
        state=state,
        hole=list(state.get("your_cards", [])),
        board=list(state.get("community_cards", [])),
        street=street,
        pot=max(1, int(state.get("pot", 0))),
        owed=max(0, int(state.get("amount_owed", 0))),
        stack=max(0, int(state.get("your_stack", 0))),
        my_in=max(0, int(state.get("your_bet_this_street", 0))),
        current_bet=max(0, int(state.get("current_bet", 0))),
        min_raise_to=max(0, int(state.get("min_raise_to", 0))),
        can_check=bool(state.get("can_check", False)),
        active_players=active,
        pressure=pressure,
    )


def hand_key(hole: list[str]) -> str:
    if len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if RANKS.index(r1) < RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


def preflop_raise_count(v: FullhouseView) -> int:
    return sum(
        1 for action in v.state.get("action_log", [])
        if action.get("street") == "preflop" and action.get("action") in ("raise", "all_in")
    )


def legal_raise(v: FullhouseView, total_amount: int) -> dict:
    max_total = v.my_in + v.stack
    if max_total <= 0:
        return passive(v)
    amount = max(int(total_amount), v.min_raise_to)
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": amount}


def passive(v: FullhouseView) -> dict:
    if v.can_check or v.owed <= 0:
        return {"action": "check"}
    return {"action": "call"}


def fold_or_check(v: FullhouseView) -> dict:
    return {"action": "check"} if v.can_check or v.owed <= 0 else {"action": "fold"}


def legalize(v: FullhouseView, action: dict) -> dict:
    name = action.get("action")
    if name == "raise":
        return legal_raise(v, int(action.get("amount", 0)))
    if name == "check" and not v.can_check:
        return {"action": "call"} if v.owed <= max(1, v.stack) * 0.05 else {"action": "fold"}
    if name in {"fold", "check", "call", "all_in"}:
        return action
    return fold_or_check(v)


def equity_vs_random(hole: list[str], board: list[str], iters: int = 64) -> float:
    if len(hole) != 2:
        return 0.0
    used = set(hole) | set(board)
    deck = [c for c in FULL_DECK if c not in used]
    needed = max(0, 5 - len(board))
    wins = 0.0
    samples = 0
    for _ in range(max(1, iters)):
        if len(deck) < 2 + needed:
            break
        sample = random.sample(deck, 2 + needed)
        opp = sample[:2]
        final_board = board + sample[2:]
        mine = eval7.evaluate([eval7.Card(c) for c in hole + final_board])
        theirs = eval7.evaluate([eval7.Card(c) for c in opp + final_board])
        wins += 1.0 if mine > theirs else 0.5 if mine == theirs else 0.0
        samples += 1
    return wins / max(samples, 1)


def equity_vs_pool(hole: list[str], board: list[str], pool: list[list[str]], iters: int = 64) -> float:
    if len(hole) != 2:
        return 0.0
    used = set(hole) | set(board)
    deck = [c for c in FULL_DECK if c not in used]
    needed = max(0, 5 - len(board))
    wins = 0.0
    samples = 0
    for _ in range(max(1, iters)):
        opp = random.choice(pool) if pool else random.sample(deck, 2)
        if len(opp) != 2 or opp[0] in used or opp[1] in used or opp[0] == opp[1]:
            continue
        runout_pool = [c for c in deck if c not in opp]
        if len(runout_pool) < needed:
            continue
        final_board = board + (random.sample(runout_pool, needed) if needed else [])
        mine = eval7.evaluate([eval7.Card(c) for c in hole + final_board])
        theirs = eval7.evaluate([eval7.Card(c) for c in opp + final_board])
        wins += 1.0 if mine > theirs else 0.5 if mine == theirs else 0.0
        samples += 1
    return wins / max(samples, 1)


def range_pool(used: set[str], ranks: str, limit: int, suited_bias: float = 0.0) -> list[list[str]]:
    out: list[list[str]] = []
    ordered = list(reversed(ranks))
    for i, r1 in enumerate(ordered):
        for r2 in ordered[i:]:
            for s1 in "shdc":
                for s2 in "shdc":
                    if r1 == r2 and s1 == s2:
                        continue
                    if r1 != r2 and s1 != s2 and random.random() < suited_bias:
                        continue
                    c1, c2 = r1 + s1, r2 + s2
                    if c1 == c2 or c1 in used or c2 in used:
                        continue
                    out.append([c1, c2])
                    if len(out) >= limit:
                        return out
    return out


def has_draw(cards: list[str]) -> bool:
    suits = [c[1] for c in cards if len(c) == 2]
    if any(suits.count(suit) >= 4 for suit in "shdc"):
        return True
    ranks = {RANKS.index(c[0]) for c in cards if len(c) == 2 and c[0] in RANKS}
    return any(len(ranks & set(range(start, start + 5))) >= 4 for start in range(9))

