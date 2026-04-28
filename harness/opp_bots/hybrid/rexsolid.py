"""RexSolid — a 'solid + cautious exploiter' designed to the spec in
docs/kb/opponent-bot-distribution.md (the user-quoted philosophy):

   game state -> hand/equity evaluator -> baseline strategy
   -> opponent adjustment -> risk control -> action

Differences from the retired RexFold-v1 prototype:
  * Sample-capped exploit: needs 30+ hands of data before deviating from
    blueprint, vs RexFold's 12. Defends against "overfit early and self-destruct".
  * Conservative deviation magnitudes (max 1.3x, vs RexFold's 1.8x), so
    being wrong about an opponent loses less.
  * Never bluff-raises facing aggression — calls, folds, or value-raises only.
  * Tighter preflop ranges in early position; same wide button.
  * Monte Carlo equity at every postflop decision (no shortcuts).
  * Hard risk control: never put >35% stack in without top-10% holding.
  * Pot-odds based call/fold; equity vs pot odds is the decision core.

Self-contained — no external dependencies on the project bot package, so it loads
the same way the engine's own reference bots do.
"""
from __future__ import annotations

import math
import random

import eval7  # treys-shim on Windows; real eval7 in sandbox

BOT_NAME = "RexSolid"

# ---------------------------------------------------------------------------
# Hand & equity primitives
# ---------------------------------------------------------------------------

_RANKS = "23456789TJQKA"
_SUITS = "shdc"
_FULL_DECK = [r + s for r in _RANKS for s in _SUITS]


def _hand_key(hole):
    if not hole or len(hole) != 2:
        return "??"
    r1, s1 = hole[0][0], hole[0][1]
    r2, s2 = hole[1][0], hole[1][1]
    if _RANKS.index(r1) < _RANKS.index(r2):
        r1, s1, r2, s2 = r2, s2, r1, s1
    if r1 == r2:
        return r1 + r2
    return r1 + r2 + ("s" if s1 == s2 else "o")


_PREFLOP_CACHE: dict[str, float] = {}


def _equity(hole, board, iters):
    """Monte Carlo win probability vs one random hand."""
    used = set(hole) | set(board)
    deck = [c for c in _FULL_DECK if c not in used]
    needed = 5 - len(board)
    wins = 0.0
    for _ in range(iters):
        sample = random.sample(deck, 2 + needed)
        opp = sample[:2]
        future = list(board) + sample[2:2 + needed]
        my = eval7.evaluate([eval7.Card(c) for c in hole + future])
        their = eval7.evaluate([eval7.Card(c) for c in opp + future])
        if my < their:
            wins += 1
        elif my == their:
            wins += 0.5
    return wins / iters


def _preflop_eq(hole):
    k = _hand_key(hole)
    if k in _PREFLOP_CACHE:
        return _PREFLOP_CACHE[k]
    e = _equity(hole, [], iters=400)
    _PREFLOP_CACHE[k] = e
    return e


# ---------------------------------------------------------------------------
# Preflop chart — 6-max GTO-leaning, position-aware
# ---------------------------------------------------------------------------

OPEN_EARLY = {"AA","KK","QQ","JJ","TT","99","88",
              "AKs","AQs","AJs","ATs","KQs","KJs","QJs",
              "AKo","AQo"}
OPEN_MID = OPEN_EARLY | {"77","66",
                          "A9s","A8s","A7s","A5s","KTs","K9s",
                          "QTs","JTs","T9s","98s","87s",
                          "AJo","KQo"}
OPEN_LATE = OPEN_MID | {"55","44","33","22",
                         "A6s","A4s","A3s","A2s","K8s","K7s","K6s","K5s","K4s",
                         "Q9s","Q8s","J9s","J8s","T8s","97s","86s","76s","65s","54s",
                         "ATo","A9o","KJo","KTo","QJo","QTo","JTo"}

# Pure value 3-bet — no light bluffs in cautious mode
THREE_BET_VALUE = {"AA","KK","QQ","JJ","AKs","AKo"}

# Hands that prefer to call a single open
CALL_VS_OPEN = {"TT","99","88","77","66","55",
                "AQs","AJs","ATs","KJs","KTs","QJs","QTs","JTs","T9s","98s","87s","76s",
                "AQo","AJo","KQo"}


def _position_tier(seat, dealer, n):
    rel = (seat - dealer) % n
    if n == 2:
        return "BTN" if rel == 0 else "BB"
    if rel == 0:
        return "BTN"
    if rel == 1:
        return "SB"
    if rel == 2:
        return "BB"
    if rel == n - 1:
        return "CO"
    return "EARLY"


def _open_set(tier):
    if tier in ("BTN", "SB"):
        return OPEN_LATE
    if tier == "CO":
        return OPEN_MID
    return OPEN_EARLY


# ---------------------------------------------------------------------------
# Per-process opponent model
# ---------------------------------------------------------------------------

_STATS: dict = {}            # seat -> dict of counters
_CUR_HAND = None
_HAND_ACTIONS_SEEN = 0
_HAND_FIRST_PFR = None
_HAND_VPIPED = set()


def _ensure(seat):
    if seat not in _STATS:
        _STATS[seat] = {
            "hands": 0, "vpip": 0, "pfr": 0, "agg": 0, "calls": 0,
            "folds_to_3bet_opp": 0, "folds_to_3bet": 0,
            "cbet_opp": 0, "cbets": 0,
            "bet_sizes": [],
        }
    return _STATS[seat]


def _observe(state, my_seat):
    global _CUR_HAND, _HAND_ACTIONS_SEEN, _HAND_FIRST_PFR, _HAND_VPIPED
    hand_id = state.get("hand_id")
    n = len(state.get("players", []))
    if hand_id != _CUR_HAND:
        _CUR_HAND = hand_id
        _HAND_ACTIONS_SEEN = 0
        _HAND_FIRST_PFR = None
        _HAND_VPIPED = set()
        for seat in range(n):
            if seat != my_seat:
                _ensure(seat)["hands"] += 1
    log = state.get("action_log", [])
    new = log[_HAND_ACTIONS_SEEN:]
    for a in new:
        seat = a.get("seat")
        atype = a.get("action")
        amt = a.get("amount", 0)
        street = a.get("street", state.get("street"))
        if seat is None or seat == my_seat:
            continue
        s = _ensure(seat)
        if street == "preflop":
            if atype in ("call", "raise", "all_in") and seat not in _HAND_VPIPED:
                _HAND_VPIPED.add(seat)
                s["vpip"] += 1
            if atype in ("raise", "all_in"):
                if _HAND_FIRST_PFR is None:
                    _HAND_FIRST_PFR = seat
                    s["pfr"] += 1
        if atype in ("raise", "bet", "all_in"):
            s["agg"] += 1
            if amt > 0 and state.get("pot", 0) > 0:
                s["bet_sizes"].append(amt / max(state["pot"], 1))
        elif atype == "call":
            s["calls"] += 1
        if street == "flop" and seat == _HAND_FIRST_PFR:
            s["cbet_opp"] += 1
            if atype in ("raise", "bet", "all_in"):
                s["cbets"] += 1
    _HAND_ACTIONS_SEEN = len(log)


def _opp_seat(state, my_seat):
    log = state.get("action_log", [])
    for a in reversed(log):
        if a.get("seat") != my_seat and a.get("action") in ("raise", "bet", "all_in", "call"):
            return a.get("seat")
    n = len(state.get("players", []))
    for s in range(n):
        if s != my_seat:
            return s
    return None


def _archetype(seat):
    s = _STATS.get(seat)
    if not s or s["hands"] < 30:  # CAUTION: needs 30 hands before deviating
        return "unknown"
    vpip = s["vpip"] / max(s["hands"], 1)
    pfr = s["pfr"] / max(s["hands"], 1)
    af = s["agg"] / max(s["calls"], 1)
    if vpip > 0.45 and af < 1.0:
        return "calling_station"
    if vpip > 0.40 and af > 2.5:
        return "maniac"
    if vpip < 0.18:
        return "nit"
    if vpip < 0.27 and pfr > 0.18:
        return "TAG"
    if pfr > 0.28:
        return "LAG"
    return "default"


# Conservative exploit: smaller magnitude than RexFold
EXPLOIT = {
    "unknown":         {"bluff": 1.0, "value_thick": 1.0, "hero_call": 1.0, "open_wider": 1.0},
    "calling_station": {"bluff": 0.4, "value_thick": 1.3, "hero_call": 1.2, "open_wider": 1.0},
    "maniac":          {"bluff": 0.6, "value_thick": 1.0, "hero_call": 1.3, "open_wider": 0.9},
    "nit":             {"bluff": 1.3, "value_thick": 0.9, "hero_call": 0.8, "open_wider": 1.2},
    "TAG":             {"bluff": 1.0, "value_thick": 1.0, "hero_call": 1.0, "open_wider": 1.0},
    "LAG":             {"bluff": 0.95, "value_thick": 1.05, "hero_call": 1.05, "open_wider": 1.0},
    "default":         {"bluff": 1.0, "value_thick": 1.0, "hero_call": 1.0, "open_wider": 1.0},
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _has_pf_aggression(log):
    for a in log:
        if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"):
            return True
    return False


def _three_bet_count(log):
    return sum(1 for a in log
               if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"))


def _legal_raise(amount, state):
    stack = state["your_stack"]
    my_in = state.get("your_bet_this_street", 0)
    min_total = state["min_raise_to"]
    max_total = stack + my_in
    if amount >= max_total:
        return {"action": "all_in"}
    if amount < min_total:
        amount = min_total
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": int(amount)}


def _board_texture(community):
    if not community:
        return {"dry": True, "wet": False, "paired": False, "monotone": False}
    ranks = [c[0] for c in community]
    suits = [c[1] for c in community]
    paired = len(set(ranks)) < len(ranks)
    monotone = len(set(suits)) == 1
    rv = "23456789TJQKA"
    rank_idx = sorted([rv.index(r) for r in ranks])
    connected = (max(rank_idx) - min(rank_idx)) <= 4 if len(rank_idx) >= 3 else False
    wet = monotone or connected or len(set(suits)) <= 2
    return {"dry": not wet and not paired, "wet": wet, "paired": paired, "monotone": monotone}


def _fallback(state):
    if state.get("can_check"):
        return {"action": "check"}
    pot = state.get("pot", 0)
    owed = state.get("amount_owed", 0)
    if pot > 0 and owed / max(pot, 1) <= 0.2:
        return {"action": "call"}
    return {"action": "fold"}


# ---------------------------------------------------------------------------
# decide()
# ---------------------------------------------------------------------------

def decide(state):
    try:
        my_seat = state["seat_to_act"]
        n = len(state.get("players", []))
        dealer = 0
        for a in state.get("action_log", []):
            if a.get("action") == "blind" and a.get("kind") == "small":
                dealer = a.get("seat", 0) if n == 2 else (a.get("seat", 0) - 1) % n
                break

        try:
            _observe(state, my_seat)
        except Exception:
            pass

        opp = _opp_seat(state, my_seat)
        arche = _archetype(opp) if opp is not None else "unknown"
        mults = EXPLOIT.get(arche, EXPLOIT["unknown"])

        street = state["street"]
        hole = state["your_cards"]
        community = state.get("community_cards", [])
        pot = state["pot"]
        owed = state["amount_owed"]
        stack = state["your_stack"]
        my_in = state.get("your_bet_this_street", 0)
        can_check = state["can_check"]
        min_raise_to = state["min_raise_to"]

        # ---- HARD risk control: never put >35% stack in without top-10% ----
        cost_ratio = owed / max(stack + my_in, 1)
        TOP10 = {"AA","KK","QQ","JJ","TT","99","AKs","AKo","AQs","AQo","AJs","KQs"}
        key = _hand_key(hole)
        if owed > 0 and cost_ratio > 0.35:
            if key not in TOP10:
                return {"action": "fold"} if not can_check else {"action": "check"}

        # ---- Preflop ----
        if street == "preflop":
            log = state.get("action_log", [])
            n_raises = _three_bet_count(log)
            has_aggr = _has_pf_aggression(log)
            facing_3bet = n_raises >= 2
            tier = _position_tier(my_seat, dealer, n)
            open_set = _open_set(tier)

            # Facing a 3-bet: 4-bet only with QQ+/AK, fold rest
            if facing_3bet:
                if key in {"AA","KK","QQ","AKs","AKo"}:
                    target = int(state.get("current_bet", 100) * 2.3)
                    return _legal_raise(max(target, min_raise_to), state)
                # JJ/TT vs 3bet: call at most 25% stack
                if key in {"JJ","TT","AQs","AQo"} and cost_ratio < 0.25:
                    return {"action": "call"}
                if can_check:
                    return {"action": "check"}
                return {"action": "fold"}

            # Facing an open
            if has_aggr:
                if key in THREE_BET_VALUE:
                    target = int(state.get("current_bet", 100) * 3.0)
                    return _legal_raise(max(target, min_raise_to), state)
                if key in CALL_VS_OPEN and cost_ratio < 0.20:
                    return {"action": "call"}
                # Hero-call boost (capped)
                if mults["hero_call"] > 1.1 and cost_ratio < 0.15 and _preflop_eq(hole) > 0.45:
                    return {"action": "call"}
                if can_check:
                    return {"action": "check"}
                return {"action": "fold"}

            # Unopened pot — open or check
            if key in open_set:
                bb = 100
                target = int(bb * 2.5)
                return _legal_raise(max(target, min_raise_to), state)
            if can_check:
                return {"action": "check"}
            return {"action": "fold"}

        # ---- Postflop: equity-driven core ----
        iters = {"flop": 100, "turn": 80, "river": 60}.get(street, 80)
        eq = _equity(hole, community, iters=iters)
        tex = _board_texture(community)
        spr = stack / max(pot, 1)

        # Determine if we were the pre-flop aggressor
        log = state.get("action_log", [])
        last_pf_aggr = None
        for a in log:
            if a.get("street") == "preflop" and a.get("action") in ("raise", "all_in"):
                last_pf_aggr = a.get("seat")
        we_aggr = (last_pf_aggr == my_seat)

        if can_check:
            # Value-bet strong holdings
            if eq >= 0.65 * (1.0 / mults["value_thick"]):
                size = int(pot * (0.66 if tex["wet"] else 0.55) * mults["value_thick"])
                size = max(size + my_in, min_raise_to)
                return _legal_raise(size, state)
            # Cbet bluff if we were the aggressor (capped frequency)
            if we_aggr and tex["dry"] and random.random() < 0.55 * mults["bluff"]:
                size = int(pot * 0.5)
                size = max(size + my_in, min_raise_to)
                return _legal_raise(size, state)
            return {"action": "check"}

        # Facing a bet — equity vs pot odds, with realisation factor
        pot_odds = owed / (pot + owed)
        needed = pot_odds / 0.85  # realisation factor
        # Hero-call boost only nudges marginal calls (capped)
        adj_needed = needed - 0.04 * (mults["hero_call"] - 1.0)

        # Strong: raise for value
        if eq >= adj_needed + 0.18 and eq >= 0.55:
            size = int((pot + owed) * 0.9 * mults["value_thick"]) + owed + my_in
            size = max(size, min_raise_to)
            return _legal_raise(size, state)

        if eq >= adj_needed:
            return {"action": "call"}
        return {"action": "fold"}

    except BaseException:
        return _fallback(state) if isinstance(state, dict) else {"action": "fold"}
