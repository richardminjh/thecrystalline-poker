"""Tag action_log entries with the street they happened on.

The fullhouse engine emits action_log entries as {seat, action, amount}
with no street field. To compute things like "was this player the preflop
aggressor" or "facing a 3-bet preflop", we need to know which street each
entry belongs to.

This module reconstructs street tags by simulating the betting sequence:
- Preflop starts immediately after the blinds.
- A street ends when all active (non-folded, non-all-in) players have
  matched the current bet AND have acted at least once this street.
- The next street begins on the entry after the closing action.
"""
from __future__ import annotations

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

    bet_this_street: dict[int, int] = {}
    folded: set[int] = set()
    all_in: set[int] = set()
    has_acted_this_street: set[int] = set()
    current_bet = 0

    def reset_street():
        nonlocal current_bet
        bet_this_street.clear()
        has_acted_this_street.clear()
        current_bet = 0

    for entry in action_log:
        seat = entry.get("seat")
        atype = entry.get("action")
        amount = entry.get("amount", 0)
        new_entry = dict(entry)
        new_entry["street"] = streets[min(street_idx, 3)]
        tagged.append(new_entry)

        if atype in _BLIND_ACTIONS:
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
            has_acted_this_street.clear()
            has_acted_this_street.add(seat)
        elif atype == "all_in":
            bet_this_street[seat] = amount
            if amount > current_bet:
                current_bet = amount
                has_acted_this_street.clear()
                has_acted_this_street.add(seat)
            all_in.add(seat)

        active_seats = [s for s in range(n_players) if s not in folded and s not in all_in]
        all_acted = all(s in has_acted_this_street for s in active_seats)
        all_matched = all(
            bet_this_street.get(s, 0) == current_bet
            for s in active_seats
        )

        if all_acted and all_matched and len(active_seats) >= 1:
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


def facing_4bet_preflop(tagged_log: list[dict]) -> bool:
    """Are there 3+ raises preflop?"""
    return count_preflop_raises(tagged_log) >= 3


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
    return 0