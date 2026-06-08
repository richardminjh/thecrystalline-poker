"""Replay top qualifier log decisions against two bot variants.

Public logs do not include exact action-request states, so this reconstructs
the state at hero decision points from visible betting history and revealed
hero cards. It is intended for regression checks, not exact tournament replay.

Usage:
  python harness/qualifier_log_variant_replay.py \
    --log-dir /path/to/game-logs \
    --base harness/variants/old.py \
    --candidate submission/bot.py \
    --out harness/archive/replay.json
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


BOT_NAME = "TheCrystalline"
STARTING_STACK = 10_000
STREETS = ["preflop", "flop", "turn", "river"]
BLINDS = {"small_blind", "big_blind"}


def _load_bot(path: Path, name: str):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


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


def _replay_hand_decision_states(match: dict, hand: dict, alive: list[str], stacks_by_id: dict[str, int]):
    hero = next(b for b in match["bots"] if b["bot_name"] == BOT_NAME)
    hero_id = hero["bot_id"]
    hero_hole = hand.get("revealed_cards", {}).get(hero_id)

    local_stacks = [stacks_by_id[bid] for bid in alive]
    bets = [0 for _ in alive]
    folded = [False for _ in alive]
    allin = [False for _ in alive]
    pot = 0
    current_bet = 0
    street_idx = 0
    needs = None
    action_prefix: list[dict] = []
    decisions = []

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

        if hero_hole and alive[seat] == hero_id:
            street = STREETS[street_idx]
            state = _state_for_decision(
                action_prefix=action_prefix,
                street=street,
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
            decisions.append({
                "street": street,
                "actual": dict(action),
                "state": state,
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
    return decisions, contribution


def _decision_dist(mod, state: dict, n: int) -> dict:
    out: dict[str, int] = {}
    for i in range(n):
        reset = getattr(mod, "reset_match_state", None)
        if callable(reset):
            reset()
        random.seed(i)
        action = mod.decide(copy.deepcopy(state))
        key = json.dumps(action, sort_keys=True)
        out[key] = out.get(key, 0) + 1
    return {k: out[k] for k in sorted(out)}


def _summarize_hand(entry: dict, base_mod, cand_mod, samples: int) -> dict:
    decisions = entry["decisions"]
    last = decisions[-1] if decisions else None
    changed = []
    for idx, decision in enumerate(decisions):
        base = _decision_dist(base_mod, decision["state"], samples)
        cand = _decision_dist(cand_mod, decision["state"], samples)
        if base != cand:
            changed.append({
                "idx": idx,
                "street": decision["street"],
                "actual": decision["actual"],
                "board": decision["state"]["community_cards"],
                "pot": decision["state"]["pot"],
                "owed": decision["state"]["amount_owed"],
                "stack": decision["state"]["your_stack"],
                "base": base,
                "candidate": cand,
            })
    last_base = _decision_dist(base_mod, last["state"], samples) if last else {}
    last_cand = _decision_dist(cand_mod, last["state"], samples) if last else {}
    return {
        "round": entry["round"],
        "match": entry["match"][:8],
        "hand": entry["hand"],
        "delta": entry["delta"],
        "before": entry["before"],
        "after": entry["after"],
        "hole": entry["hole"],
        "board": entry["board"],
        "last_decision": None if last is None else {
            "street": last["street"],
            "actual": last["actual"],
            "pot": last["state"]["pot"],
            "owed": last["state"]["amount_owed"],
            "stack": last["state"]["your_stack"],
            "board": last["state"]["community_cards"],
        },
        "last_base": last_base,
        "last_candidate": last_cand,
        "changed_decisions": changed,
    }


def collect(log_dir: Path) -> tuple[list[dict], int]:
    seen = set()
    hands = []
    for path in sorted(log_dir.glob("*.json")):
        match = json.loads(path.read_text())
        match_id = match.get("match_id", path.name)
        if match_id in seen:
            continue
        seen.add(match_id)
        hero = next(b for b in match["bots"] if b["bot_name"] == BOT_NAME)
        hero_id = hero["bot_id"]
        bots = sorted(match["bots"], key=lambda b: (b.get("seat") if b.get("seat") is not None else 99, b["bot_name"]))
        order = [b["bot_id"] for b in bots]
        stacks = {bid: STARTING_STACK for bid in order}
        for hand in match.get("hands", []):
            alive = [bid for bid in order if stacks.get(bid, 0) > 0]
            if len(alive) < 2:
                break
            before = stacks.get(hero_id, 0)
            decisions, _contribution = _replay_hand_decision_states(match, hand, alive, stacks)
            after = stacks.get(hero_id, 0)
            if before == after or not decisions:
                continue
            hands.append({
                "round": match.get("round"),
                "match": match_id,
                "hand": hand.get("hand_num"),
                "delta": after - before,
                "before": before,
                "after": after,
                "hole": decisions[-1]["state"]["your_cards"],
                "board": hand.get("community_cards", []),
                "decisions": decisions,
            })
    return hands, len(seen)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--log-dir", required=True)
    parser.add_argument("--base", required=True)
    parser.add_argument("--candidate", required=True)
    parser.add_argument("--samples", type=int, default=40)
    parser.add_argument("--top", type=int, default=20)
    parser.add_argument("--out", required=True)
    args = parser.parse_args()

    base_mod = _load_bot(Path(args.base).resolve(), "base_variant")
    cand_mod = _load_bot(Path(args.candidate).resolve(), "candidate_variant")
    hands, n_matches = collect(Path(args.log_dir))
    top_losses = sorted(hands, key=lambda h: h["delta"])[:args.top]
    top_wins = sorted(hands, key=lambda h: -h["delta"])[:args.top]
    report = {
        "n_unique_matches": n_matches,
        "n_replayable_delta_hands": len(hands),
        "samples": args.samples,
        "base": args.base,
        "candidate": args.candidate,
        "top_losses": [_summarize_hand(h, base_mod, cand_mod, args.samples) for h in top_losses],
        "top_wins": [_summarize_hand(h, base_mod, cand_mod, args.samples) for h in top_wins],
    }
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"[wrote] {out}")
    print(f"matches={n_matches} replayable_delta_hands={len(hands)}")
    print(f"changed_top_losses={sum(1 for h in report['top_losses'] if h['changed_decisions'])}")
    print(f"changed_top_wins={sum(1 for h in report['top_wins'] if h['changed_decisions'])}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
