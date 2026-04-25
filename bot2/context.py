"""HandContext: a normalized, type-checked view of game state.

Every downstream function takes a HandContext, not a raw state dict. This
makes testing trivial and centralizes all the gnarly state interpretation
in one place.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from .util.street import (
    tag_streets,
    has_preflop_aggressor,
    facing_3bet_preflop,
    facing_4bet_preflop,
    is_preflop_aggressor,
    infer_dealer_seat,
    count_preflop_raises,
)


# 6-max position labels, ordered by relative seat from dealer
# rel_seat_from_dealer = (my_seat - dealer_seat) % n_players
# For 6-max: 0=BTN, 1=SB, 2=BB, 3=UTG, 4=MP, 5=CO
_POSITION_BY_REL_6MAX = ["BTN", "SB", "BB", "UTG", "MP", "CO"]
_POSITION_BY_REL_5MAX = ["BTN", "SB", "BB", "UTG", "CO"]
_POSITION_BY_REL_4MAX = ["BTN", "SB", "BB", "CO"]
_POSITION_BY_REL_3MAX = ["BTN", "SB", "BB"]
_POSITION_BY_REL_HU = ["SB", "BB"]  # In HU, dealer = SB, other = BB

BIG_BLIND = 100  # engine constant


@dataclass
class HandContext:
    """Normalized view of one decision's game state."""
    # Basics
    street: str
    hole: list[str]
    board: list[str]
    pot: int
    owed: int
    my_stack: int
    my_seat: int
    can_check: bool
    min_raise_to: int
    my_bet_this_street: int

    # Stack math
    spr: float                # stack-to-pot ratio (post-call effective)
    eff_stack: int            # effective stack (min of mine and active opp)
    eff_stack_bb: float       # effective stack in big blinds

    # Position
    position: str             # "UTG", "MP", "CO", "BTN", "SB", "BB"
    n_players: int            # total seats at table
    n_active: int             # not folded, not all-in
    dealer_seat: int

    # Action history
    tagged_log: list[dict]
    is_aggressor: bool        # we were the last preflop raiser
    facing_3bet: bool
    facing_4bet: bool
    n_preflop_raises: int

    # Opponents
    primary_opponent: int | None  # most recent aggressor; None if no aggression yet
    active_opponents: list[int]   # seats of all non-folded non-all-in opps

    # Raw state passthrough (escape hatch for things we didn't model)
    raw: dict = field(default_factory=dict, repr=False)

    @classmethod
    def from_state(cls, state: dict) -> "HandContext":
        """Construct a HandContext from the raw engine state dict."""
        action_log = state.get("action_log", []) or []
        players = state.get("players", []) or []
        n_players = len(players)
        my_seat = state.get("seat_to_act", 0)
        hole = state.get("your_cards", []) or []
        board = state.get("community_cards", []) or []
        pot = state.get("pot", 0) or 0
        owed = state.get("amount_owed", 0) or 0
        my_stack = state.get("your_stack", 0) or 0
        can_check = bool(state.get("can_check", False))
        min_raise_to = state.get("min_raise_to", BIG_BLIND) or BIG_BLIND
        my_bet_this_street = state.get("your_bet_this_street", 0) or 0
        street = state.get("street", "preflop") or "preflop"

        # Tag the log once
        tagged_log = tag_streets(action_log, n_players=n_players)

        # Dealer + position
        dealer_seat = infer_dealer_seat(action_log, n_players=n_players)
        position = _seat_to_position(my_seat, dealer_seat, n_players)

        # Active opponents
        active_opponents = []
        for p in players:
            if p.get("seat") == my_seat:
                continue
            if p.get("is_folded") or p.get("state") == "folded":
                continue
            if p.get("is_all_in") or p.get("state") == "all_in":
                # All-in is technically still an opponent; include but flag
                active_opponents.append(p.get("seat"))
            elif p.get("state") == "active" or not p.get("is_folded"):
                active_opponents.append(p.get("seat"))

        n_active = 1 + len(active_opponents)  # us + active opps

        # Effective stack
        opp_stacks = [
            p.get("stack", 0) for p in players
            if p.get("seat") != my_seat
            and not p.get("is_folded")
            and (p.get("state") != "folded")
        ]
        if opp_stacks:
            eff_stack = min(my_stack, max(opp_stacks))
        else:
            eff_stack = my_stack
        eff_stack_bb = eff_stack / max(BIG_BLIND, 1)

        # SPR (post-call effective). Use pot+owed as denominator.
        denom = max(pot + owed, 1)
        spr = (eff_stack - owed) / denom if eff_stack > owed else 0.0
        spr = max(spr, 0.0)

        # Aggression flags
        is_agg = is_preflop_aggressor(tagged_log, my_seat)
        f3b = facing_3bet_preflop(tagged_log)
        f4b = facing_4bet_preflop(tagged_log)
        n_raises = count_preflop_raises(tagged_log)

        # Primary opponent: most recent non-self actor with aggressive action
        primary_opp = _find_primary_opponent(tagged_log, my_seat)

        return cls(
            street=street,
            hole=list(hole),
            board=list(board),
            pot=pot,
            owed=owed,
            my_stack=my_stack,
            my_seat=my_seat,
            can_check=can_check,
            min_raise_to=min_raise_to,
            my_bet_this_street=my_bet_this_street,
            spr=spr,
            eff_stack=eff_stack,
            eff_stack_bb=eff_stack_bb,
            position=position,
            n_players=n_players,
            n_active=n_active,
            dealer_seat=dealer_seat,
            tagged_log=tagged_log,
            is_aggressor=is_agg,
            facing_3bet=f3b,
            facing_4bet=f4b,
            n_preflop_raises=n_raises,
            primary_opponent=primary_opp,
            active_opponents=active_opponents,
            raw=state,
        )


def _seat_to_position(seat: int, dealer_seat: int, n_players: int) -> str:
    """Map (seat, dealer, n) to a position label."""
    if n_players < 2:
        return "BTN"
    rel = (seat - dealer_seat) % n_players
    table = {
        2: _POSITION_BY_REL_HU,
        3: _POSITION_BY_REL_3MAX,
        4: _POSITION_BY_REL_4MAX,
        5: _POSITION_BY_REL_5MAX,
        6: _POSITION_BY_REL_6MAX,
    }.get(n_players, _POSITION_BY_REL_6MAX)
    if rel < len(table):
        return table[rel]
    # Fallback for unusual table sizes
    return "BTN"


def _find_primary_opponent(tagged_log: list[dict], my_seat: int) -> int | None:
    """Find the most recent opponent who raised, bet, or all-in'd."""
    for entry in reversed(tagged_log):
        seat = entry.get("seat")
        action = entry.get("action")
        if seat is None or seat == my_seat:
            continue
        if action in ("raise", "bet", "all_in"):
            return seat
    return None