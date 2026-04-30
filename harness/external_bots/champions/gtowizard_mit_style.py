"""GTO Wizard MIT-style Fullhouse adapter.

This is an original adapter inspired by the public GTO Wizard MIT Pokerbots
entry's engineering style: small filters compose into an action, with robust
defaults and explicit risk caps. It is not a copy of the Auction Hold'em bot.
"""
from __future__ import annotations

import random

import eval7

BOT_NAME = "GTOWizard-MIT-Style"

_RANKS = "23456789TJQKA"
_FULL_DECK = [r + s for r in _RANKS for s in "shdc"]
_LINEAR_OPEN = {
    "AA", "KK", "QQ", "JJ", "TT", "99", "88", "77", "66",
    "AKs", "AQs", "AJs", "ATs", "A9s", "KQs", "KJs", "KTs", "QJs", "QTs", "JTs", "T9s",
    "AKo", "AQo", "AJo", "KQo",
}
_POLAR_3BET = {"AA", "KK", "QQ", "AKs", "AKo", "A5s", "A4s", "KTs", "QTs"}


def decide(game_state: dict) -> dict:
    try:
        state = game_state
        action = _base_policy(state)
        action = _apply_price_filter(state, action)
        action = _apply_stack_filter(state, action)
        action = _apply_legality_filter(state, action)
        return action
    except BaseException:
        return _safe_fallback(game_state)


def _base_policy(state: dict) -> dict:
    street = state["street"]
    if street == "preflop":
        return _preflop_policy(state)

    hole = state["your_cards"]
    board = state.get("community_cards", [])
    pot = max(1, int(state.get("pot", 0)))
    owed = int(state.get("amount_owed", 0))
    my_in = int(state.get("your_bet_this_street", 0))
    eq = _equity(hole, board, iters=42 if street == "flop" else 32)
    nut_adv = _nut_advantage_proxy(hole, board)
    draw = _has_draw(hole + board)
    pot_odds = owed / (pot + owed) if owed > 0 else 0.0

    if state.get("can_check"):
        if eq + nut_adv >= 0.70:
            return {"action": "raise", "amount": my_in + int(pot * 0.72)}
        if eq >= 0.52 and draw and random.random() < 0.48:
            return {"action": "raise", "amount": my_in + int(pot * 0.46)}
        if eq <= 0.30 and random.random() < 0.06:
            return {"action": "raise", "amount": my_in + int(pot * 0.34)}
        return {"action": "check"}

    if eq + nut_adv >= max(0.58, pot_odds + 0.18):
        return {"action": "raise", "amount": my_in + owed + int((pot + owed) * 0.62)}
    if eq + (0.05 if draw else 0.0) >= pot_odds:
        return {"action": "call"}
    return {"action": "fold"}


def _preflop_policy(state: dict) -> dict:
    key = _hand_key(state.get("your_cards", []))
    owed = int(state.get("amount_owed", 0))
    stack = max(1, int(state.get("your_stack", 0)))
    my_in = int(state.get("your_bet_this_street", 0))
    current = max(100, int(state.get("current_bet", 100)))
    raises = _preflop_raises(state)

    if raises >= 2:
        if key in {"AA", "KK", "QQ", "AKs"}:
            return {"action": "raise", "amount": int(current * 2.1)}
        if key in {"JJ", "TT", "AKo", "AQs"} and owed < stack * 0.10:
            return {"action": "call"}
        return {"action": "fold"} if owed else {"action": "check"}
    if raises == 1:
        if key in _POLAR_3BET:
            return {"action": "raise", "amount": int(current * 2.85)}
        if key in _LINEAR_OPEN and owed < stack * 0.08:
            return {"action": "call"}
        return {"action": "fold"} if owed else {"action": "check"}
    if key in _LINEAR_OPEN:
        players = _active_players(state)
        open_size = 220 if players >= 5 else 260
        return {"action": "raise", "amount": my_in + open_size}
    return {"action": "check"} if state.get("can_check") else {"action": "fold"}


def _apply_price_filter(state: dict, action: dict) -> dict:
    if action.get("action") not in ("call", "raise"):
        return action
    owed = int(state.get("amount_owed", 0))
    pot = max(1, int(state.get("pot", 0)))
    stack = max(1, int(state.get("your_stack", 0)))
    if action["action"] == "call" and owed > max(pot * 0.72, stack * 0.26):
        return {"action": "fold"} if not state.get("can_check") else {"action": "check"}
    if action["action"] == "raise" and int(action.get("amount", 0)) > stack * 0.62 + int(state.get("your_bet_this_street", 0)):
        if owed and owed <= pot * 0.36:
            return {"action": "call"}
        return {"action": "check"} if state.get("can_check") else {"action": "fold"}
    return action


def _apply_stack_filter(state: dict, action: dict) -> dict:
    if action.get("action") != "raise":
        return action
    amount = int(action.get("amount", 0))
    my_in = int(state.get("your_bet_this_street", 0))
    stack = int(state.get("your_stack", 0))
    max_total = my_in + stack
    if amount >= max_total * 0.94:
        strong_pre = state.get("street") == "preflop" and _hand_key(state.get("your_cards", [])) in {"AA", "KK", "QQ", "AKs"}
        strong_post = state.get("street") != "preflop" and _equity(state["your_cards"], state.get("community_cards", []), iters=20) >= 0.74
        if strong_pre or strong_post:
            return {"action": "all_in"}
        return {"action": "call"} if state.get("amount_owed", 0) else {"action": "check"}
    return action


def _apply_legality_filter(state: dict, action: dict) -> dict:
    name = action.get("action")
    if name == "check" and not state.get("can_check"):
        return {"action": "call"} if state.get("amount_owed", 0) <= state.get("your_stack", 0) * 0.05 else {"action": "fold"}
    if name != "raise":
        return action if name in {"fold", "check", "call", "all_in"} else _safe_fallback(state)
    amount = max(int(action.get("amount", 0)), int(state.get("min_raise_to", 0)))
    my_in = int(state.get("your_bet_this_street", 0))
    max_total = int(state.get("your_stack", 0)) + my_in
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": amount}


def _equity(hole: list[str], board: list[str], iters: int) -> float:
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed)
        final_board = board + sample[2:]
        mine = eval7.evaluate([eval7.Card(c) for c in hole + final_board])
        theirs = eval7.evaluate([eval7.Card(c) for c in sample[:2] + final_board])
        wins += 1.0 if mine < theirs else 0.5 if mine == theirs else 0.0
    return wins / iters


def _nut_advantage_proxy(hole: list[str], board: list[str]) -> float:
    ranks = [c[0] for c in hole + board]
    pair_bonus = 0.05 if any(ranks.count(r) >= 2 and r in "AKQJT" for r in ranks) else 0.0
    ace_bonus = 0.025 if any(c[0] == "A" for c in hole) else 0.0
    return pair_bonus + ace_bonus


def _has_draw(cards: list[str]) -> bool:
    suits = [c[1] for c in cards]
    if any(suits.count(s) >= 4 for s in "shdc"):
        return True
    rank_set = {_RANKS.index(c[0]) for c in cards}
    return any(len(rank_set & set(range(start, start + 5))) >= 4 for start in range(9))


def _preflop_raises(state: dict) -> int:
    return sum(
        1 for action in state.get("action_log", [])
        if action.get("street") == "preflop" and action.get("action") in ("raise", "all_in")
    )


def _active_players(state: dict) -> int:
    return sum(1 for p in state.get("players", []) if not p.get("is_folded")) or 2


def _hand_key(hole: list[str]) -> str:
    if len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANKS.index(r1) < _RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


def _safe_fallback(state: dict) -> dict:
    if isinstance(state, dict) and state.get("can_check"):
        return {"action": "check"}
    return {"action": "fold"}

