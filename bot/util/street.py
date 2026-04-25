"""Tag action_log entries with the street they happened on.

The engine emits action_log entries as {seat, action, amount} with no street
field. To compute things like "was this player the preflop aggressor" or
"facing a 3-bet preflop", we need to know which street each entry belongs to.

This module reconstructs street tags by simulating the betting sequence:
- Preflop starts immediately after the blinds.
- A street ends when all active (non-folded, non-all-in) players have matched
  the current_bet AND the BB has had its option (preflop only).
- The next street begins on the entry after that closing action.

We don't have access to "who's all-in / folded" at each historical point,
but we can compute it as we walk the log forward.
"""
from __future__ import annotations

from typing import Iterable

# Action types that close out the betting from a player on this street
_CLOSE_ACTIONS = {"call", "check", "fold"}
_AGGRESSIVE = {"raise", "all_in", "bet"}
_BLIND_ACTIONS = {"small_blind", "big_blind"}


def tag_streets(action_log: list[dict], n_players: int) -> list[dict]:
    """Return action_log entries each annotated with a 'street' key.

    Mutates a copy; original log is unchanged. Streets are: preflop, flop,
    turn, river. Blinds are tagged 'preflop'.
    """
    if not action_log:
        return []

    tagged: list[dict] = []
    streets = ["preflop", "flop", "turn", "river"]
    street_idx = 0

    # Track per-seat: total contributed this street, folded, all-in
    bet_this_street: dict[int, int] = {}
    folded: set[int] = set()
    all_in: set[int] = set()
    has_acted_this_street: set[int] = set()
    current_bet = 0
    last_aggressor: int | None = None

    def reset_street():
        nonlocal current_bet, last_aggressor
        bet_this_street.clear()
        has_acted_this_street.clear()
        current_bet = 0
        last_aggressor = None

    for i, entry in enumerate(action_log):
        seat = entry.get("seat")
        atype = entry.get("action")
        amount = entry.get("amount", 0)
        new_entry = dict(entry)
        new_entry["street"] = streets[min(street_idx, 3)]
        tagged.append(new_entry)

        if atype in _BLIND_ACTIONS:
            # Posting blinds doesn't close the street; preflop continues
            bet_this_street[seat] = amount
            current_bet = max(current_bet, amount)
            continue

        if seat is not None:
            has_acted_this_street.add(seat)

        if atype == "fold":
            folded.add(seat)
        elif atype == "call":
            paid = current_bet - bet_this_street.get(seat, 0)
            bet_this_street[seat] = bet_this_street.get(seat, 0) + paid
        elif atype in ("raise", "bet"):
            bet_this_street[seat] = amount
            current_bet = amount
            last_aggressor = seat
            # Aggression reopens action — others must act again
            has_acted_this_street.clear()
            has_acted_this_street.add(seat)
        elif atype == "all_in":
            bet_this_street[seat] = amount
            if amount > current_bet:
                current_bet = amount
                last_aggressor = seat
                has_acted_this_street.clear()
                has_acted_this_street.add(seat)
            all_in.add(seat)

        # Did this action close the street?
        # Street closes when every still-active seat has acted AND matched current_bet,
        # OR is folded/all-in.
        active_seats = [s for s in range(n_players) if s not in folded and s not in all_in]
        # Preflop edge case: BB has option even if their bet equals current_bet
        # (because they posted, so technically already "matched"). We approximate
        # by requiring last_aggressor to NOT be None preflop, OR everyone who
        # hasn't folded/all-in has acted.
        all_acted = all(s in has_acted_this_street for s in active_seats)
        all_matched = all(
            bet_this_street.get(s, 0) == current_bet
            for s in active_seats
        )

        # Special preflop case: the limp-around (everyone calls BB, BB checks)
        # On preflop, BB has option even though their posted blind matches.
        # We handle this by checking that everyone has acted (BB's check
        # included).

        if all_acted and all_matched and len(active_seats) >= 1:
            # Street closes after this action — but only advance if there's
            # actually another street to advance to (river is terminal)
            if street_idx < 3 and len(active_seats) >= 2:
                street_idx += 1
                reset_street()

    return tagged


def is_preflop_aggressor(tagged_log: list[dict], seat: int) -> bool:
    """Was this seat the last to raise/all_in preflop?"""
    last = None
    for entry in tagged_log:
        if entry["street"] == "preflop" and entry["action"] in ("raise", "all_in"):
            last = entry["seat"]
    return last == seat


def count_preflop_raises(tagged_log: list[dict]) -> int:
    """How many raise/all_in actions happened preflop? Blinds don't count."""
    return sum(
        1 for e in tagged_log
        if e["street"] == "preflop" and e["action"] in ("raise", "all_in")
    )


def has_preflop_aggressor(tagged_log: list[dict]) -> bool:
    """Did anyone raise/all_in preflop?"""
    return count_preflop_raises(tagged_log) >= 1


def facing_3bet_preflop(tagged_log: list[dict]) -> bool:
    """Are there 2+ raises preflop (an open and a 3-bet)?"""
    return count_preflop_raises(tagged_log) >= 2


def infer_dealer_seat(action_log: list[dict], n_players: int) -> int:
    """Find the small blind poster, then derive dealer.

    HU: dealer = SB seat. Otherwise: dealer = SB - 1 (mod n).
    """
    for entry in action_log:
        if entry.get("action") == "small_blind":
            sb = entry.get("seat", 0)
            if n_players == 2:
                return sb
            return (sb - 1) % n_players
    return 0  # fallback if no SB found