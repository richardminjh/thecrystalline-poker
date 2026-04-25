"""Per-seat frequency counter for poker opponents.

Pure data. No inference. No decisions.

Usage:
    tracker = StatTracker()
    # at end of each hand:
    tracker.observe_hand(action_log, n_players, board_streets_dealt, hero_seat)
    # then:
    counts = tracker.counts(seat=2)  # dict of raw counts

The Bayesian profile and range inference layers consume these raw counts.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from ..util.street import tag_streets


@dataclass
class SeatCounts:
    """Raw per-seat event counters. All start at 0."""
    # Preflop opportunity counters
    hands_dealt: int = 0
    hands_voluntary: int = 0      # called or raised preflop (excludes blinds)
    hands_pfr: int = 0            # raised or all-in preflop (excludes blinds)
    hands_3bet: int = 0           # 2nd-or-later raise preflop
    hands_4bet: int = 0           # 3rd-or-later raise preflop

    # Facing-3bet opportunities (we opened, someone 3-bet, what did this seat do?)
    faced_3bet: int = 0
    folded_to_3bet: int = 0
    called_3bet: int = 0
    four_bet_response: int = 0

    # Postflop: as preflop aggressor (potential c-bet spots)
    cbet_opportunities: int = 0
    cbets: int = 0

    # Postflop: facing a c-bet (folded? called? raised?)
    faced_cbet: int = 0
    folded_to_cbet: int = 0

    # Turn / river barreling (for the preflop aggressor)
    turn_bet_opportunities: int = 0
    turn_bets: int = 0
    river_bet_opportunities: int = 0
    river_bets: int = 0

    # General aggression: fraction of postflop actions that are bet/raise
    postflop_actions: int = 0
    postflop_aggressive: int = 0


@dataclass
class StatTracker:
    """Tracks event counts per seat across many hands."""
    seat_counts: dict[int, SeatCounts] = field(default_factory=dict)

    def _seat(self, seat: int) -> SeatCounts:
        if seat not in self.seat_counts:
            self.seat_counts[seat] = SeatCounts()
        return self.seat_counts[seat]

    def observe_hand(self, action_log: list[dict], n_players: int) -> None:
        """Walk one completed hand's action_log and update counters."""
        if not action_log:
            return

        tagged = tag_streets(action_log, n_players=n_players)

        # Track which seats were dealt in (saw the hand at all)
        seats_in_hand = self._seats_dealt(tagged, n_players)
        for s in seats_in_hand:
            self._seat(s).hands_dealt += 1

        # Walk preflop actions
        self._update_preflop(tagged, seats_in_hand)

        # Walk postflop actions (cbet, fold-to-cbet, turn/river bets)
        self._update_postflop(tagged)

        # General aggression
        self._update_aggression(tagged)

    def _seats_dealt(self, tagged: list[dict], n_players: int) -> set[int]:
        """All seats that posted blinds or took at least one action."""
        seats = set()
        for entry in tagged:
            s = entry.get("seat")
            if s is not None:
                seats.add(s)
        # If a seat didn't act, it could still have been dealt and folded
        # silently in some engines — but our engine always emits an action.
        return seats

    def _update_preflop(self, tagged: list[dict], seats_in_hand: set[int]) -> None:
        """Update VPIP / PFR / 3-bet / 4-bet / fold-to-3-bet counters."""
        preflop = [e for e in tagged if e["street"] == "preflop"]
        if not preflop:
            return

        # Track running raise count and the opener seat
        n_raises = 0
        opener_seat: int | None = None
        three_bettor_seat: int | None = None

        # First pass: classify each action
        # We only count an action toward VPIP/PFR if it's the seat's first
        # voluntary action (i.e. we don't double-count the same seat's
        # multiple raises in a single street).
        seats_with_voluntary: set[int] = set()
        seats_with_pfr: set[int] = set()
        seats_with_3bet: set[int] = set()
        seats_with_4bet: set[int] = set()

        for entry in preflop:
            seat = entry["seat"]
            action = entry["action"]

            if action in ("small_blind", "big_blind"):
                continue

            if action in ("call",):
                seats_with_voluntary.add(seat)
            elif action in ("raise", "all_in"):
                seats_with_voluntary.add(seat)
                seats_with_pfr.add(seat)
                n_raises += 1
                if n_raises == 1:
                    opener_seat = seat
                elif n_raises == 2:
                    three_bettor_seat = seat
                    seats_with_3bet.add(seat)
                elif n_raises >= 3:
                    seats_with_4bet.add(seat)

        # Increment voluntary / PFR / 3bet / 4bet counters
        for seat in seats_with_voluntary:
            self._seat(seat).hands_voluntary += 1
        for seat in seats_with_pfr:
            self._seat(seat).hands_pfr += 1
        for seat in seats_with_3bet:
            self._seat(seat).hands_3bet += 1
        for seat in seats_with_4bet:
            self._seat(seat).hands_4bet += 1

        # Facing-3-bet: if there was a 3-bet, the opener faced it. What did
        # they do?
        if three_bettor_seat is not None and opener_seat is not None:
            opener_response = self._opener_response_to_3bet(preflop, opener_seat, three_bettor_seat)
            sc = self._seat(opener_seat)
            sc.faced_3bet += 1
            if opener_response == "fold":
                sc.folded_to_3bet += 1
            elif opener_response == "call":
                sc.called_3bet += 1
            elif opener_response == "raise":
                sc.four_bet_response += 1

    def _opener_response_to_3bet(
        self, preflop: list[dict], opener_seat: int, three_bettor_seat: int
    ) -> str | None:
        """What did the opener do after the 3-bet? fold/call/raise/None."""
        # Find the 3-bet entry, then look at next action by opener
        seen_3bet = False
        for entry in preflop:
            if not seen_3bet:
                if entry.get("seat") == three_bettor_seat and entry.get("action") in ("raise", "all_in"):
                    seen_3bet = True
                continue
            if entry.get("seat") == opener_seat:
                action = entry.get("action")
                if action == "fold":
                    return "fold"
                if action == "call":
                    return "call"
                if action in ("raise", "all_in"):
                    return "raise"
        return None  # opener never got to act after the 3-bet (unusual)

    def _update_postflop(self, tagged: list[dict]) -> None:
        """Update c-bet, fold-to-cbet, turn-bet, river-bet counters."""
        # Determine preflop aggressor (last raiser preflop)
        preflop = [e for e in tagged if e["street"] == "preflop"]
        pfa = None
        for entry in preflop:
            if entry["action"] in ("raise", "all_in"):
                pfa = entry["seat"]

        if pfa is None:
            return

        for street in ("flop", "turn", "river"):
            street_actions = [e for e in tagged if e["street"] == street]
            if not street_actions:
                continue

            # Did the PFA get the chance to bet? Yes if they had any action
            # this street (engine prompts every active player).
            pfa_actions = [e for e in street_actions if e["seat"] == pfa]
            if not pfa_actions:
                continue

            sc = self._seat(pfa)
            first_pfa_action = pfa_actions[0]

            if street == "flop":
                sc.cbet_opportunities += 1
                if first_pfa_action["action"] in ("bet", "raise", "all_in"):
                    sc.cbets += 1
            elif street == "turn":
                sc.turn_bet_opportunities += 1
                if first_pfa_action["action"] in ("bet", "raise", "all_in"):
                    sc.turn_bets += 1
            elif street == "river":
                sc.river_bet_opportunities += 1
                if first_pfa_action["action"] in ("bet", "raise", "all_in"):
                    sc.river_bets += 1

            # Now: did the PFA's first action this street include a bet?
            # If so, the next-acting players "faced a c-bet" (or turn/river
            # bet). Track fold-to-cbet for the flop only.
            if street == "flop" and first_pfa_action["action"] in ("bet", "raise", "all_in"):
                # Find the response from each non-PFA actor that came after
                # the PFA's bet
                responses_after = []
                seen_pfa_bet = False
                for entry in street_actions:
                    if not seen_pfa_bet:
                        if entry["seat"] == pfa and entry["action"] in ("bet", "raise", "all_in"):
                            seen_pfa_bet = True
                        continue
                    if entry["seat"] != pfa:
                        responses_after.append(entry)

                # For each unique seat that responded, record their first response
                seen_seats: set[int] = set()
                for r in responses_after:
                    s = r["seat"]
                    if s in seen_seats:
                        continue
                    seen_seats.add(s)
                    other = self._seat(s)
                    other.faced_cbet += 1
                    if r["action"] == "fold":
                        other.folded_to_cbet += 1

    def _update_aggression(self, tagged: list[dict]) -> None:
        """For each postflop action, count bet/raise as aggressive."""
        for entry in tagged:
            if entry["street"] == "preflop":
                continue
            seat = entry.get("seat")
            action = entry.get("action")
            if seat is None or action is None:
                continue
            if action in ("call", "check", "bet", "raise", "all_in"):
                sc = self._seat(seat)
                sc.postflop_actions += 1
                if action in ("bet", "raise", "all_in"):
                    sc.postflop_aggressive += 1

    def counts(self, seat: int) -> SeatCounts:
        """Get raw counts for a seat (creates default if unseen)."""
        return self._seat(seat)

    def all_seats(self) -> list[int]:
        return sorted(self.seat_counts.keys())