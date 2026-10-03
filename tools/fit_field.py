"""Fit a behavioural clone of the real field from recorded games.

    .venv/bin/python tools/fit_field.py data/replays/*.json

For every action by every bot in the replays (hole cards are recorded for all seats) we record
the situation - street, hand strength bucket, position, what it faced - and what the bot did.
The result, opponents/field_data.json, holds empirical action probabilities and bet-size
ratios per situation for three play styles (tight / standard / loose, by the bot's VPIP).
opponents/fieldbot.py plays by these tables, giving a sparring partner that behaves like the
real tournament field instead of like my guesses about it.
"""
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "opponents"))

from fieldlib import PRE_EDGES, POST_EDGES, position_bucket, pre_bucket, post_strength, ratio_bucket  # noqa: E402


def style_of(vpip):
    return "tight" if vpip < 0.12 else "loose" if vpip > 0.30 else "std"


def contexts(path):
    """Yield (bot, hole, board, street, to_call, pot, my_bet, cur, behind, level, action, amount) for each action."""
    hands = json.load(open(path))["hands"]
    n = len(hands[0]["seat_map"])
    for h in hands:
        sm = h["seat_map"]
        contrib = [0] * n
        sb_seat, bb_seat = (1 % n, 2 % n)
        contrib[sb_seat], contrib[bb_seat] = 1, 2
        bets = [0] * n
        bets[sb_seat], bets[bb_seat] = 1, 2
        cur, street, board, level = 2, "preflop", [], 0
        for e in h["events"]:
            if e["type"] == "street":
                street, board = e["street"], e["board"]
                bets, cur = [0] * n, 0
            elif e["type"] == "action":
                s = e["seat"]
                pre_order = (s - 3) % n
                behind = n - 1 - pre_order
                yield (sm[s], h["holes"][str(s)], list(board), street, cur - bets[s], sum(contrib), bets[s],
                       cur, behind, level, e["action"], e["amount"], n)
                if e["action"] == "call":
                    contrib[s] += e["amount"]
                    bets[s] += e["amount"]
                elif e["action"] == "raise":
                    contrib[s] += e["amount"] - bets[s]
                    cur = e["amount"]
                    bets[s] = e["amount"]
                    if street == "preflop":
                        level += 1


def main():
    paths = sys.argv[1:]
    manifest_path = os.path.join(ROOT, "data", "replays", "manifest.json")
    manifest = json.load(open(manifest_path)) if os.path.exists(manifest_path) else {}
    bot_names = [json.load(open(manifest_path))[os.path.basename(p)[:-5]] if os.path.basename(p)[:-5] in manifest else None
                 for p in paths]
    games_per_name = {}
    for names in bot_names:
        for nm in names or []:
            games_per_name[nm] = games_per_name.get(nm, 0) + 1
    named = {nm for nm, c in games_per_name.items() if c >= 3 and not nm.startswith("MAC Projects")}
    # pass 1: VPIP per (game, bot) to assign styles
    vp = defaultdict(lambda: [0, 0])
    for gi, path in enumerate(paths):
        seen_hand = set()
        for (bot, hole, board, street, to_call, pot, my_bet, cur, behind, level, action, amount, n) in contexts(path):
            pass
    # VPIP from the raw events
    for gi, path in enumerate(paths):
        hands = json.load(open(path))["hands"]
        for h in hands:
            sm = h["seat_map"]
            for b in range(len(sm)):
                vp[(gi, b)][1] += 1
            voluntary = set()
            for e in h["events"]:
                if e["type"] == "action" and e["street"] == "preflop" and e["action"] in ("call", "raise"):
                    voluntary.add(sm[e["seat"]])
            for b in voluntary:
                vp[(gi, b)][0] += 1
    style = {k: style_of(v[0] / max(v[1], 1)) for k, v in vp.items()}
    print("styles:", {s: sum(1 for x in style.values() if x == s) for s in ("tight", "std", "loose")})

    # pass 2: tallies
    keys = ("tight", "std", "loose", "all") + tuple(sorted(named))
    tally = {st: defaultdict(lambda: defaultdict(float)) for st in keys}
    sizes = {st: defaultdict(list) for st in keys}
    for gi, path in enumerate(paths):
        for (bot, hole, board, street, to_call, pot, my_bet, cur, behind, level, action, amount, n) in contexts(path):
            if street == "preflop":
                key = f"pre|{pre_bucket(hole)}|{position_bucket(behind)}|{min(level, 2)}"
                size = (amount / max(cur, 2)) if action == "raise" else None  # raise-to as a multiple of the current bet
            else:
                strength = post_strength(hole, board)
                bucket = next(i for i, e in enumerate(POST_EDGES) if strength <= e)
                pot_before = max(pot, 1)
                facing = ratio_bucket(to_call / max(pot_before - to_call, 1)) if to_call > 0 else 0
                key = f"post|{street}|{bucket}|{facing}"
                size = ((amount - my_bet) / pot_before) if action == "raise" else None
            who = [style[(gi, bot)], "all"]
            if bot_names[gi] and bot_names[gi][bot] in named:
                who.append(bot_names[gi][bot])
            for st in who:
                tally[st][key][action] += 1
                if size is not None:
                    sizes[st][key].append(round(size, 2))
    out = {"pre_edges": PRE_EDGES, "post_edges": POST_EDGES, "cells": {}, "sizes": {}}
    for st in tally:
        out["cells"][st] = {k: dict(v) for k, v in tally[st].items()}
        out["sizes"][st] = {k: v for k, v in sizes[st].items()}
    path = os.path.join(ROOT, "opponents", "field_data.json")
    json.dump(out, open(path, "w"))
    print(f"wrote {path}: {sum(len(v) for v in out['cells'].values())} cells, "
          f"{int(sum(sum(c.values()) for c in tally['all'].values()))} decisions")


if __name__ == "__main__":
    main()
