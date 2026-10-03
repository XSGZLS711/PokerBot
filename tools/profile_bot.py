"""Reverse-engineer one bot's strategy from every recorded game it appears in.

    .venv/bin/python tools/profile_bot.py jongwon [--games data/replays/manifest.json]

Because replays include every player's hole cards (also when folded), we can tabulate exactly
which hands the bot opens, 3-bets, calls and folds with, how it sizes bets and how bet frequency
depends on hand strength. We cannot see its code - only what it does.
"""
import argparse
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "opponents"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from brain.cards import parse_all  # noqa: E402
from brain.ranges import hand_pct  # noqa: E402
from fieldlib import post_strength  # noqa: E402
from fit_field import contexts  # noqa: E402

PCT_EDGES = [0.05, 0.10, 0.15, 0.20, 0.30, 0.40, 0.55, 0.75, 1.01]


def bucket(p, edges=PCT_EDGES):
    return next(i for i, e in enumerate(edges) if p < e)


def label(i, edges=PCT_EDGES):
    lo = 0 if i == 0 else edges[i - 1]
    return f"{int(lo * 100):>2}-{min(int(edges[i] * 100), 100):<3}%"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("--manifest", default=os.path.join(ROOT, "data", "replays", "manifest.json"))
    ap.add_argument("--show-hands", action="store_true")
    a = ap.parse_args()
    man = json.load(open(a.manifest))
    games = [(gid, names.index(a.name)) for gid, names in man.items() if a.name in names]
    print(f"{a.name}: {len(games)} games -> {[g for g, _ in games]}\n")

    first_in = defaultdict(lambda: defaultdict(int))     # (pos, pct bucket) -> action -> n
    vs_raise = defaultdict(lambda: defaultdict(int))     # (level, pct bucket) -> action -> n
    open_sizes = defaultdict(int)
    opened_hands, folded_hands = [], []
    bet_by_strength = defaultdict(lambda: defaultdict(int))   # (street, strength bucket) -> action when checked to
    face_by_strength = defaultdict(lambda: defaultdict(int))  # strength bucket -> action when facing a bet
    bet_sizes = defaultdict(list)                              # strength bucket -> pot ratios
    chips = 0
    pots_no_showdown = 0

    for gid, bot in games:
        path = os.path.join(ROOT, "data", "replays", gid + ".json")
        for (b, hole, board, street, to_call, pot, my_bet, cur, behind, level, action, amount, n) in contexts(path):
            if b != bot:
                continue
            h = parse_all(hole)
            if street == "preflop":
                p = hand_pct(h[0], h[1])
                pos = "late" if behind <= 2 else "mid" if behind <= 4 else "early"
                if level == 0 and to_call > 0:
                    first_in[(pos, bucket(p))][action] += 1
                    if action == "raise":
                        open_sizes[amount] += 1
                        opened_hands.append((p, " ".join(hole), pos))
                    elif action == "fold":
                        folded_hands.append((p, " ".join(hole), pos))
                elif level >= 1:
                    vs_raise[(min(level, 2), bucket(p))][action] += 1
            else:
                s = post_strength(hole, board)
                sb = bucket(1 - s, [0.05, 0.15, 0.30, 0.50, 0.75, 1.01])  # 0 = nuts-ish ... 5 = air
                if to_call <= 0:
                    bet_by_strength[(street, sb)][action] += 1
                    if action == "raise":
                        bet_sizes[sb].append(round((amount - my_bet) / max(pot, 1), 2))
                else:
                    face_by_strength[sb][action] += 1

    names_s = ["top 5% (nuts/monsters)", "5-15%", "15-30%", "30-50%", "50-75%", "bottom 25% (air)"]
    print("FIRST-IN preflop (nobody has raised): action by hand strength percentile and position")
    print(f"{'hand pct':<10}" + "".join(f"{pos:>26}" for pos in ("early", "mid", "late")))
    for bi in range(len(PCT_EDGES)):
        row = f"{label(bi):<10}"
        for pos in ("early", "mid", "late"):
            c = first_in.get((pos, bi), {})
            tot = sum(c.values())
            row += f"{('raise %d/%d' % (c.get('raise', 0), tot)) if tot else '-':>26}"
        print(row)
    print("open raise sizes (chips):", dict(sorted(open_sizes.items())))
    if a.show_hands:
        print("weakest hands opened:", sorted(opened_hands, reverse=True)[:12])
        print("strongest hands folded first-in:", sorted(folded_hands)[:8])

    print("\nFACING A RAISE preflop: fold / call / reraise by hand strength (level 1 = vs open, 2 = vs 3bet+)")
    for lvl in (1, 2):
        for bi in range(len(PCT_EDGES)):
            c = vs_raise.get((lvl, bi))
            if c:
                print(f"  level {lvl} {label(bi)}: " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))

    print("\nPOSTFLOP, checked to / first to act: bet frequency by made-hand strength (rank among all hands)")
    for street in ("flop", "turn", "river"):
        line = f"  {street:<6}"
        for sb in range(6):
            c = bet_by_strength.get((street, sb), {})
            tot = sum(c.values())
            line += f"  {names_s[sb].split(' ')[0]:>6}: {c.get('raise', 0)}/{tot}"
        print(line)
    print("  bet size / pot by strength:", {names_s[k].split(' ')[0]: (round(sum(v) / len(v), 2), len(v)) for k, v in sorted(bet_sizes.items())})

    print("\nPOSTFLOP, facing a bet: fold / call / raise by made-hand strength")
    for sb in range(6):
        c = face_by_strength.get(sb)
        if c:
            tot = sum(c.values())
            print(f"  {names_s[sb]:<26} n={tot:<3} " + ", ".join(f"{k} {100 * v // tot}%" for k, v in sorted(c.items())))


if __name__ == "__main__":
    main()
