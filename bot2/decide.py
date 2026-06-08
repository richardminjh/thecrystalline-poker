from .context import HandContext, BIG_BLIND
from .decision import Decision
from .preflop import preflop_action
from .postflop import postflop_action
from .safety import safe_action
from .opponent.stats import StatTracker
from .opponent.profile import ProfileTable

BOT_NAME = "TheCrystalline"
BOT_AVATAR = "robot_2"

# --- Per-match opponent state ---
# These persist across all decisions within a single match. They're
# reset implicitly when the engine starts a new Python process for
# the next match.
_TRACKER = StatTracker()
_LAST_HAND_ID: str | None = None
_LAST_ACTION_LOG: list[dict] = []
_LAST_N_PLAYERS: int = 0


def reset_match_state() -> None:
    """Reset per-match opponent tracking for in-process harnesses.

    The engine normally starts a fresh Python process per match. Local harnesses
    run many matches in one process, so they call this hook between seeds.
    """
    global _TRACKER, _LAST_HAND_ID, _LAST_ACTION_LOG, _LAST_N_PLAYERS
    _TRACKER = StatTracker()
    _LAST_HAND_ID = None
    _LAST_ACTION_LOG = []
    _LAST_N_PLAYERS = 0


def decide(game_state: dict) -> dict:
    """Engine-facing entry point.

    Returns one of:
      {"action": "fold"}
      {"action": "check"}
      {"action": "call"}
      {"action": "raise", "amount": <total_bet>}
      {"action": "all_in"}

    Wraps everything in try/except. Returns safe_action() on any failure.
    Maintains a StatTracker across hands within the match.
    """
    try:
        _update_tracker_on_new_hand(game_state)

        ctx = HandContext.from_state(game_state)

        # Build profiles from current tracker state (includes all completed
        # hands so far in this match)
        profile_table = ProfileTable.from_tracker(_TRACKER)
        opp_profile = (
            profile_table.get(ctx.primary_opponent)
            if ctx.primary_opponent is not None
            else None
        )

        # Cache the current state for end-of-hand observation
        _cache_current_state(game_state)

        # Dispatch by street
        if ctx.street == "preflop":
            decision = preflop_action(ctx, opp_profile=opp_profile,
                                      profile_table=profile_table)
        else:
            decision = postflop_action(ctx, opp_profile=opp_profile,
                                       profile_table=profile_table,
                                       stat_tracker=_TRACKER)

        return _decision_to_action(decision, ctx)

    except BaseException:
        return safe_action(game_state)


def _update_tracker_on_new_hand(state: dict) -> None:
    """Detect new-hand transitions; observe the previously-cached log.

    Each hand the engine assigns a new hand_id. When we see a different
    hand_id from last call, it means a new hand has started — and the
    previous hand was completed before we saw the new state. We observe
    the cached previous hand's action_log into the tracker.
    """
    global _LAST_HAND_ID

    hand_id = state.get("hand_id")
    if hand_id == _LAST_HAND_ID:
        return  # same hand, nothing to do

    # New hand detected. Observe the previous hand's cached log.
    if _LAST_ACTION_LOG and _LAST_N_PLAYERS > 0:
        _TRACKER.observe_hand(_LAST_ACTION_LOG, n_players=_LAST_N_PLAYERS)

    _LAST_HAND_ID = hand_id


def _cache_current_state(state: dict) -> None:
    """Cache the latest action_log for observation when next hand starts."""
    global _LAST_ACTION_LOG, _LAST_N_PLAYERS
    _LAST_ACTION_LOG = list(state.get("action_log", []) or [])
    _LAST_N_PLAYERS = len(state.get("players", []) or [])

def _decision_to_action(decision: Decision, ctx: HandContext) -> dict:
    """Convert a policy Decision into a valid engine action dict.

    Handles legal-bet snapping (min raise, all-in fallback when raise > stack).
    """
    kind = decision.kind

    if kind == "fold":
        # Don't fold for free — check if we can
        if ctx.can_check:
            return {"action": "check"}
        return {"action": "fold"}

    if kind == "check":
        if ctx.can_check:
            return {"action": "check"}
        # A policy check while facing a bet means an upstream guard declined to
        # continue. Calling here can turn a safety decision into a call-off.
        return {"action": "fold"}

    if kind == "call":
        if ctx.can_check:
            return {"action": "check"}
        return {"action": "call"}

    if kind == "shove" or kind == "five_bet_shove":
        return {"action": "all_in"}

    # Raise variants — compute target amount
    if kind in ("open_raise", "three_bet", "four_bet", "bet", "raise"):
        target = _compute_raise_amount(decision, ctx)
        return _legal_raise(target, ctx)

    # Unknown kind — safety
    if ctx.can_check:
        return {"action": "check"}
    return {"action": "fold"}


def _compute_raise_amount(decision: Decision, ctx: HandContext) -> int:
    """Convert size_bb or size_frac into a target chip amount.

    For preflop raises: usually size_bb (e.g. 2.5 BB open).
      We multiply by current_bet for 3-bets/4-bets.
    For postflop bets: size_frac of pot.
    """
    kind = decision.kind
    bb = BIG_BLIND

    if kind == "open_raise":
        # size_bb is the open size in BB
        return int((decision.size_bb or 2.5) * bb)

    if kind == "three_bet":
        # 3-bet size: ~3x the current_bet
        current_bet = ctx.raw.get("current_bet", bb * 3) or bb * 3
        return int(current_bet * 3.0)

    if kind == "four_bet":
        # 4-bet size: ~2.3x the 3-bet (smaller multiple to keep SPR sane)
        current_bet = ctx.raw.get("current_bet", bb * 9) or bb * 9
        return int(current_bet * 2.3)

    if kind == "bet" or kind == "raise":
        # Postflop: size_frac is fraction of pot; total bet = my_bet_this_street + size_frac*pot
        size_frac = decision.size_frac or 0.66
        pot = ctx.pot
        # The amount we want to add this street
        chips_to_add = int(pot * size_frac)
        # Total bet (engine wants total): owed + my_bet_this_street + chips
        # For a "bet" (no current bet), it's just my_bet + chips
        # For a "raise" (facing bet), it's current_bet + chips (where chips = our raise-by amount)
        current_bet = ctx.raw.get("current_bet", 0) or 0
        if current_bet == 0:
            # We're betting into a checked-around pot
            return ctx.my_bet_this_street + chips_to_add
        # Raising over their bet
        return current_bet + chips_to_add

    # Fallback: min legal raise
    return ctx.min_raise_to


def _legal_raise(amount: int, ctx: HandContext) -> dict:
    """Snap raise to legal bounds. If can't make a real raise, all-in."""
    my_in = ctx.my_bet_this_street
    my_stack = ctx.my_stack
    min_total = ctx.min_raise_to
    max_total = my_stack + my_in

    if amount >= max_total:
        return {"action": "all_in"}
    if amount < min_total:
        amount = min_total
    if amount >= max_total:
        return {"action": "all_in"}
    return {"action": "raise", "amount": int(amount)}
