"""Hand equity primitives.

Two main functions:
- equity_vs_random: classic Monte Carlo vs uniform-random opponent hands
- equity_vs_range: Monte Carlo vs a weighted distribution of hands

The second is the core range-aware fix. A naive baseline computes equity vs
random everywhere, even on the river facing a 3-barrel - where opponent's
range is narrow and crushes us. equity_vs_range gives the right answer.
"""
from __future__ import annotations

import random
from functools import lru_cache
from typing import Iterable

import eval7

from .ranges import Range, hand_key

_RANKS = "23456789TJQKA"
_SUITS = "shdc"
_FULL_DECK = [r + s for r in _RANKS for s in _SUITS]


def _to_eval7(cards: Iterable[str]) -> list:
    return [eval7.Card(c) for c in cards]


def _expand_hand_key_to_combos(key: str) -> list[tuple[str, str]]:
    """Expand a hand key like 'AKs' or '88' into specific (card1, card2) tuples.

    Returns all combinations (card1, card2) where card1 != card2 and both
    are in the standard deck representation.
    """
    if len(key) == 2:  # pair, e.g. 'AA'
        rank = key[0]
        cards = [rank + s for s in _SUITS]
        combos = []
        for i in range(len(cards)):
            for j in range(i + 1, len(cards)):
                combos.append((cards[i], cards[j]))
        return combos  # 6 combos for any pair
    elif len(key) == 3:
        r1, r2, suited = key[0], key[1], key[2]
        if suited == "s":
            return [(r1 + s, r2 + s) for s in _SUITS]  # 4 combos
        else:  # offsuit
            combos = []
            for s1 in _SUITS:
                for s2 in _SUITS:
                    if s1 != s2:
                        combos.append((r1 + s1, r2 + s2))
            return combos  # 12 combos
    return []


def _build_combo_pool(villain_range: Range, dead_cards: set[str]) -> list[tuple[tuple[str, str], float]]:
    """Build the pool of villain (combo, weight) tuples, filtering out
    combos that conflict with dead cards (our hole + visible board)."""
    pool = []
    for key, weight in villain_range.items():
        if weight <= 0:
            continue
        for combo in _expand_hand_key_to_combos(key):
            if combo[0] in dead_cards or combo[1] in dead_cards:
                continue
            pool.append((combo, weight))
    return pool


def equity_vs_random(hole: list[str], board: list[str], iters: int = 200) -> float:
    """Monte Carlo win probability vs ONE random opponent hand.

    Returns 0.0 to 1.0. Ties count 0.5.
    """
    if len(hole) != 2:
        return 0.5
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed_board = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed_board)
        opp = sample[:2]
        future_board = list(board) + sample[2:2 + needed_board]
        my = eval7.evaluate(_to_eval7(hole) + _to_eval7(future_board))
        their = eval7.evaluate(_to_eval7(opp) + _to_eval7(future_board))
        if my > their:  # higher = stronger in eval7
            wins += 1.0
        elif my == their:
            wins += 0.5
    return wins / iters


def equity_vs_range(
    hole: list[str],
    board: list[str],
    villain_range: Range,
    iters: int = 200,
) -> float:
    """Monte Carlo equity vs a weighted hand distribution.

    Sample villain combos weighted by range, deal remaining board, evaluate.
    """
    if len(hole) != 2:
        return 0.5
    if not villain_range:
        return equity_vs_random(hole, board, iters)

    dead = set(hole) | set(board)
    pool = _build_combo_pool(villain_range, dead)
    if not pool:
        return equity_vs_random(hole, board, iters)

    combos, weights = zip(*pool)
    deck = [c for c in _FULL_DECK if c not in dead]
    needed_board = 5 - len(board)

    wins = 0.0
    valid_iters = 0
    # We'll attempt up to 2x iters in case of dead-card conflicts when
    # sampling board cards
    for _ in range(iters * 2):
        if valid_iters >= iters:
            break
        # Sample a villain combo by weight
        combo = random.choices(combos, weights=weights, k=1)[0]
        # Remove villain's cards from the deck for this trial
        trial_deck = [c for c in deck if c not in combo]
        if len(trial_deck) < needed_board:
            continue
        future_board = list(board) + random.sample(trial_deck, needed_board)
        my = eval7.evaluate(_to_eval7(hole) + _to_eval7(future_board))
        their = eval7.evaluate(_to_eval7(list(combo)) + _to_eval7(future_board))
        if my > their:
            wins += 1.0
        elif my == their:
            wins += 0.5
        valid_iters += 1

    if valid_iters == 0:
        return 0.5
    return wins / valid_iters


# Cached preflop equity vs random — 169 buckets, computed once per process.
_PREFLOP_EQUITY_CACHE: dict[str, float] = {}


def preflop_equity_vs_random(hole: list[str]) -> float:
    """Cached approximate equity preflop vs one random opponent."""
    key = hand_key(hole)
    if key in _PREFLOP_EQUITY_CACHE:
        return _PREFLOP_EQUITY_CACHE[key]
    val = equity_vs_random(hole, [], iters=500)
    _PREFLOP_EQUITY_CACHE[key] = val
    return val
