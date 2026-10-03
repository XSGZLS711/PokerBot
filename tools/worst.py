"""Print the biggest losing (or winning) hands of the first bot, action by action.

    .venv/bin/python tools/worst.py bot/main.py opponents/tag.py ... --seeds 10 --top 12 [--best]
"""
import argparse
import os

ap = argparse.ArgumentParser()
ap.add_argument("bots", nargs="+")
ap.add_argument("--seeds", type=int, default=10)
ap.add_argument("--top", type=int, default=12)
ap.add_argument("--best", action="store_true")
ap.add_argument("--min", type=int, default=0, help="only hands with |delta| >= this")
a = ap.parse_args()

from macpoker.cli import resolve_bot
from macpoker.match import MatchConfig, play_set
from macpoker.transport import InProcessTransport

specs = [s if s.startswith("house:") else os.path.abspath(s) for s in a.bots]
n = len(specs)
rows = []
for seed in range(1, a.seeds + 1):
    cfg = MatchConfig(seats=n, deals=100, seed=str(seed))
    for g, r in enumerate(play_set(cfg, lambda k: [InProcessTransport(resolve_bot(s), name=s) for s in specs])):
        for h in r.hands:
            rows.append((h["deltas_by_bot"][0], seed, g, h))
rows.sort(key=lambda x: -x[0] if a.best else x[0])
for delta, seed, g, h in rows[: a.top]:
    sm = h["seat_map"]
    me = sm.index(0)
    holes = h["holes"]
    print(f"\n--- seed {seed} game {g} hand {h['hand']}  hero seat {me} (button seat 0)  result {delta:+d}")
    print("   holes:", {int(s): holes[s] for s in holes}, " bot(seat)->", {s: os.path.basename(specs[sm[s]])[:6] for s in range(n)})
    street = None
    for e in h["events"]:
        if e["type"] == "street":
            print(f"   [{e['street']}] board {' '.join(e['board'])}  pot so far")
        elif e["type"] == "action":
            who = "HERO" if e["seat"] == me else f"s{e['seat']}"
            print(f"     {e['street'][:3]} {who:<5} {e['action']:<6}{e['amount'] or '':>5}   pot {e['pot']}")
        elif e["type"] == "hand_end":
            print("   final board", " ".join(e["board"]), " deltas(by seat)", e["deltas"], "revealed", e["revealed"])
