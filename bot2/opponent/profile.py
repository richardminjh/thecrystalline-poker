"""Bayesian-smoothed opponent profile.

Wraps SeatCounts with population priors to produce calibrated frequency
estimates. Below sample threshold, estimates are dominated by prior. Above
threshold, estimates are mostly data-driven.

Key principle: never act on noise. A seat with 2 hands of data should
contribute almost nothing to our decision; the prior keeps us safe.
"""
from __future__ import annotations

from dataclasses import dataclass

from .stats import SeatCounts


# --- Population priors (alpha, beta) -------------------------------------
# alpha/(alpha+beta) = prior mean
# alpha+beta = prior strength (effective sample size)

_PRIOR_VPIP = (10.0, 30.0)         # mean 0.25, strength 40
_PRIOR_PFR = (7.2, 32.8)           # mean 0.18, strength 40
_PRIOR_3BET = (1.8, 28.2)          # mean 0.06, strength 30
_PRIOR_FOLD_TO_3BET = (11.0, 9.0)  # mean 0.55, strength 20
_PRIOR_CBET = (13.0, 7.0)          # mean 0.65, strength 20
_PRIOR_FOLD_TO_CBET = (9.0, 11.0)  # mean 0.45, strength 20
_PRIOR_AGGRESSION = (8.0, 12.0)    # mean 0.40, strength 20

# Reliability threshold: this many observations of a stat means we trust it
RELIABLE_THRESHOLD = 15


def _bayes_mean(successes: float, opportunities: float, prior: tuple[float, float]) -> float:
    """Posterior mean of Beta(prior + observations).

    posterior_mean = (alpha + successes) / (alpha + beta + opportunities)
    """
    alpha, beta = prior
    return (alpha + successes) / (alpha + beta + opportunities)


def _is_reliable(opportunities: int) -> bool:
    return opportunities >= RELIABLE_THRESHOLD


@dataclass
class OpponentProfile:
    """Posterior frequency estimates for one opponent.

    Each frequency comes with a 'reliable' flag indicating whether we have
    enough data to trust it. Decisions should fall back to baseline when
    reliable is False.
    """
    seat: int
    hands_dealt: int

    # Preflop frequencies
    vpip: float
    pfr: float
    three_bet: float
    fold_to_three_bet: float

    # Postflop frequencies
    cbet: float
    fold_to_cbet: float
    aggression_factor: float

    # Reliability flags (per stat — different stats have different sample sizes)
    vpip_reliable: bool
    pfr_reliable: bool
    three_bet_reliable: bool
    fold_to_three_bet_reliable: bool
    cbet_reliable: bool
    fold_to_cbet_reliable: bool
    aggression_reliable: bool

    @classmethod
    def from_counts(cls, seat: int, counts: SeatCounts) -> "OpponentProfile":
        """Build a Bayesian profile from raw counts."""
        # Preflop
        vpip = _bayes_mean(counts.hands_voluntary, counts.hands_dealt, _PRIOR_VPIP)
        pfr = _bayes_mean(counts.hands_pfr, counts.hands_dealt, _PRIOR_PFR)
        three_bet = _bayes_mean(counts.hands_3bet, counts.hands_dealt, _PRIOR_3BET)
        fold_to_3bet = _bayes_mean(
            counts.folded_to_3bet, counts.faced_3bet, _PRIOR_FOLD_TO_3BET
        )

        # Postflop
        cbet = _bayes_mean(counts.cbets, counts.cbet_opportunities, _PRIOR_CBET)
        fold_to_cbet = _bayes_mean(
            counts.folded_to_cbet, counts.faced_cbet, _PRIOR_FOLD_TO_CBET
        )
        af = _bayes_mean(
            counts.postflop_aggressive, counts.postflop_actions, _PRIOR_AGGRESSION
        )

        return cls(
            seat=seat,
            hands_dealt=counts.hands_dealt,
            vpip=vpip,
            pfr=pfr,
            three_bet=three_bet,
            fold_to_three_bet=fold_to_3bet,
            cbet=cbet,
            fold_to_cbet=fold_to_cbet,
            aggression_factor=af,
            vpip_reliable=_is_reliable(counts.hands_dealt),
            pfr_reliable=_is_reliable(counts.hands_dealt),
            three_bet_reliable=_is_reliable(counts.hands_dealt),
            fold_to_three_bet_reliable=_is_reliable(counts.faced_3bet),
            cbet_reliable=_is_reliable(counts.cbet_opportunities),
            fold_to_cbet_reliable=_is_reliable(counts.faced_cbet),
            aggression_reliable=_is_reliable(counts.postflop_actions),
        )

    def archetype(self) -> str:
        """Coarse classification. Used as a UI hint, not a decision input.

        Decisions should consume the raw frequencies + reliable flags.
        """
        if not self.vpip_reliable:
            return "unknown"
        # Maniac: very high VPIP and PFR, lots of aggression
        if self.vpip > 0.45 and self.aggression_factor > 0.55:
            return "maniac"
        # Tight aggressive: low VPIP, high PFR/VPIP ratio
        if self.vpip < 0.25 and self.pfr / max(self.vpip, 0.01) > 0.7:
            return "tag"
        # Loose passive: high VPIP, low aggression
        if self.vpip > 0.35 and self.aggression_factor < 0.30:
            return "calling_station"
        # Tight passive (nit): very low VPIP
        if self.vpip < 0.18:
            return "nit"
        # Loose aggressive: moderate VPIP, high aggression
        if self.aggression_factor > 0.50:
            return "lag"
        return "unclassified"


@dataclass
class ProfileTable:
    """Per-seat profile lookup, computed from a StatTracker."""
    profiles: dict[int, OpponentProfile]

    @classmethod
    def from_tracker(cls, tracker) -> "ProfileTable":
        """Build all profiles from a StatTracker."""
        profiles = {}
        for seat in tracker.all_seats():
            counts = tracker.counts(seat)
            profiles[seat] = OpponentProfile.from_counts(seat, counts)
        return cls(profiles=profiles)

    def get(self, seat: int) -> OpponentProfile | None:
        """Return profile for seat. None if seat not seen."""
        return self.profiles.get(seat)

    def all_seats(self) -> list[int]:
        return sorted(self.profiles.keys())