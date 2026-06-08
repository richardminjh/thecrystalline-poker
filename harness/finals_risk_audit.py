"""Audit finals logs against the turn/river finals risk cap.

Usage:
  python harness/finals_risk_audit.py --log-dir /path/to/game-logs

The public match logs do not include full action-request states, so this script
reconstructs enough betting state to ask: "if the bot were about to take the
actual logged turn/river action, would the finals cap rewrite it?"
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from bot2.context import HandContext
from bot2.decision import Decision
from bot2.postflop import _apply_finals_turn_river_risk_cap


BOT_NAME = "TheCrystalline"
STARTING_STACK = 10_000
STREETS = ["preflop", "flop", "turn", "river"]
BLINDS = {"small_blind", "big_blind"}
AGGRESSIVE = {"raise", "all_in"}


def _decision_from_action(action: dict) -> Decision | None:
    kind = action.get("action")
    if kind == "all_in":
        return Decision(kind="shove", intent="logged_all_in")
    if kind in ("call", "raise"):
        return Decision(kind=kind, intent="logged_action")
    return None


def _board_for_street(final_board: list[str], street: str) -> list[str]:
    return {
        "preflop": [],
        "flop": final_board[:3],
        "turn": final_board[:4],
        "river": final_board[:5],
    }.get(street, final_board)


def _state_for_decision(
    *,
    action_prefix: list[dict],
    street: str,
    hero_seat: int,
    hero_hole: list[str],
    final_board: list[str],
    stacks: list[int],
    bets: list[int],
    folded: list[bool],
    allin: list[bool],
    pot: int,
    current_bet: int,
) -> dict:
    players = []
    for seat, stack in enumerate(stacks):
        state = "folded" if folded[seat] else "all_in" if allin[seat] else "active"
        players.append({
            "seat": seat,
            "bot_id": f"P{seat}",
            "stack": stack,
            "is_folded": folded[seat],
            "is_all_in": allin[seat],
            "state": state,
        })
    owed = max(0, current_bet - bets[hero_seat])
    return {
        "street": street,
        "seat_to_act": hero_seat,
        "your_cards": list(hero_hole),
        "your_stack": stacks[hero_seat],
        "your_bet_this_street": bets[hero_seat],
        "pot": pot,
        "amount_owed": owed,
        "min_raise_to": max(current_bet + 100, 100),
        "can_check": owed == 0,
        "community_cards": _board_for_street(final_board, street),
        "action_log": list(action_prefix),
        "players": players,
    }


def _replay_hand_for_cap_events(match: dict, hand: dict, alive: list[str], stacks_by_id: dict[str, int]):
    names = {b["bot_id"]: b["bot_name"] for b in match["bots"]}
    hero = next(b for b in match["bots"] if b["bot_name"] == BOT_NAME)
    hero_id = hero["bot_id"]
    hero_hole = hand.get("revealed_cards", {}).get(hero_id)
    can_audit_hero = hero_id in alive and bool(hero_hole)

    local_stacks = [stacks_by_id[bid] for bid in alive]
    bets = [0 for _ in alive]
    folded = [False for _ in alive]
    allin = [False for _ in alive]
    pot = 0
    current_bet = 0
    street_idx = 0
    needs = None
    action_prefix: list[dict] = []
    events = []

    def active():
        return {i for i, stack in enumerate(local_stacks) if stack > 0 and not folded[i] and not allin[i]}

    def remaining():
        return [i for i in range(len(alive)) if not folded[i]]

    def put_in(seat: int, amount: int) -> int:
        nonlocal current_bet, pot
        paid = max(0, min(amount, local_stacks[seat]))
        local_stacks[seat] -= paid
        bets[seat] += paid
        pot += paid
        current_bet = max(current_bet, bets[seat])
        if local_stacks[seat] == 0:
            allin[seat] = True
        return paid

    def advance_if_closed():
        nonlocal street_idx, bets, current_bet, needs
        if len(remaining()) <= 1:
            return
        if needs is not None and not needs and street_idx < 3:
            street_idx += 1
            bets = [0 for _ in alive]
            current_bet = 0
            needs = active()

    for action in hand.get("action_log", []):
        seat = action.get("seat")
        kind = action.get("action")
        amount = action.get("amount", 0) or 0
        if seat is None or seat < 0 or seat >= len(alive):
            action_prefix.append(action)
            continue

        if kind not in BLINDS and needs is None:
            needs = active()

        if can_audit_hero and alive[seat] == hero_id and STREETS[street_idx] in ("turn", "river"):
            proposed = _decision_from_action(action)
            if proposed is not None:
                state = _state_for_decision(
                    action_prefix=action_prefix,
                    street=STREETS[street_idx],
                    hero_seat=seat,
                    hero_hole=hero_hole,
                    final_board=hand.get("community_cards", []),
                    stacks=local_stacks,
                    bets=bets,
                    folded=folded,
                    allin=allin,
                    pot=pot,
                    current_bet=current_bet,
                )
                ctx = HandContext.from_state(state)
                capped = _apply_finals_turn_river_risk_cap(proposed, ctx, eq=0.0, texture={})
                if capped.kind != proposed.kind:
                    events.append({
                        "round": match.get("round"),
                        "match": match.get("match_id", "")[:8],
                        "hand": hand.get("hand_num"),
                        "street": STREETS[street_idx],
                        "hole": hero_hole,
                        "board": _board_for_street(hand.get("community_cards", []), STREETS[street_idx]),
                        "pot_before": pot,
                        "owed": max(0, current_bet - bets[seat]),
                        "stack": local_stacks[seat],
                        "actual": kind,
                        "cap": capped.kind,
                        "intent": capped.intent,
                    })

        if kind in BLINDS:
            put_in(seat, amount)
        else:
            if needs is not None:
                needs.discard(seat)
            if kind == "fold":
                folded[seat] = True
            elif kind == "call":
                put_in(seat, amount)
            elif kind == "raise":
                put_in(seat, max(0, amount - bets[seat]))
                needs = active()
                needs.discard(seat)
            elif kind == "all_in":
                put_in(seat, local_stacks[seat])
                needs = active()
                needs.discard(seat)
        action_prefix.append(action)
        advance_if_closed()

    contribution = sum(stacks_by_id[bid] - local_stacks[i] for i, bid in enumerate(alive))
    for i, bid in enumerate(alive):
        stacks_by_id[bid] = local_stacks[i]
    for winner in hand.get("winners", []):
        stacks_by_id[winner["bot_id"]] = stacks_by_id.get(winner["bot_id"], 0) + winner["amount"]
    return events, contribution


def audit(log_dir: Path) -> int:
    seen = set()
    cap_events = []
    skipped = []
    pot_mismatch_count = 0
    for path in sorted(log_dir.glob("*.json")):
        match = json.loads(path.read_text())
        match_id = match.get("match_id", path.name)
        if match_id in seen:
            continue
        seen.add(match_id)
        bots = sorted(match["bots"], key=lambda b: (b.get("seat") if b.get("seat") is not None else 99, b["bot_name"]))
        order = [b["bot_id"] for b in bots]
        stacks = {bid: STARTING_STACK for bid in order}
        pot_mismatch = False
        for hand in match.get("hands", []):
            alive = [bid for bid in order if stacks.get(bid, 0) > 0]
            if len(alive) < 2:
                break
            events, contribution = _replay_hand_for_cap_events(match, hand, alive, stacks)
            if contribution != hand.get("pot", 0):
                pot_mismatch = True
                pot_mismatch_count += 1
            cap_events.extend(events)
        hero = next(b for b in match["bots"] if b["bot_name"] == BOT_NAME)
        if stacks.get(hero["bot_id"]) != hero.get("final_stack"):
            skipped.append((match.get("round"), match_id[:8], hero.get("final_stack"), stacks.get(hero["bot_id"])))

    print(f"Audited {len(seen)} unique logs from {log_dir}")
    print(f"Potential cap rewrites: {len(cap_events)}")
    print(f"Hero-final mismatched logs: {len(skipped)}")
    print(f"Hands with public pot reconstruction mismatch: {pot_mismatch_count}")
    if skipped:
        for row in skipped:
            print(f"  quarantine R{row[0]} {row[1]} official={row[2]} reconstructed={row[3]}")
    print()
    for event in cap_events:
        print(
            f"R{event['round']} {event['match']} h{event['hand']} {event['street']} "
            f"{event['hole']} board={event['board']} stack={event['stack']} "
            f"pot={event['pot_before']} owed={event['owed']} "
            f"{event['actual']} -> {event['cap']} ({event['intent']})"
        )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-dir", required=True)
    args = parser.parse_args()
    return audit(Path(args.log_dir))


if __name__ == "__main__":
    raise SystemExit(main())
