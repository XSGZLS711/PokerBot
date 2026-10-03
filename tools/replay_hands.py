"""Print one bot's biggest hands from a downloaded replay, action by action.

    .venv/bin/python tools/replay_hands.py data/replays/x.json --bot 6 --names "a,b,..." [--top 10] [--best]
"""
import argparse
import json

ap = argparse.ArgumentParser()
ap.add_argument("path")
ap.add_argument("--bot", type=int, required=True)
ap.add_argument("--names", required=True)
ap.add_argument("--top", type=int, default=10)
ap.add_argument("--best", action="store_true")
ap.add_argument("--hand", type=int, default=None, help="print just this hand number")
a = ap.parse_args()
names = [x.strip() for x in a.names.split(",")]
hands = json.load(open(a.path))["hands"]
rows = sorted(hands, key=lambda h: -h["deltas_by_bot"][a.bot] if a.best else h["deltas_by_bot"][a.bot])
if a.hand is not None:
    rows = [h for h in hands if h["hand"] == a.hand]
for h in rows[: a.top]:
    sm = h["seat_map"]
    me = sm.index(a.bot)
    print(f"\n--- hand {h['hand']}  result {h['deltas_by_bot'][a.bot]:+d}   (button = seat 0, hero seat {me})")
    print("   holes:", {int(s): " ".join(c) for s, c in h["holes"].items()})
    print("   seats:", {s: names[sm[s]][:10] for s in range(len(sm))})
    for e in h["events"]:
        if e["type"] == "street":
            print(f"   [{e['street']}] {' '.join(e['board'])}")
        elif e["type"] == "action":
            who = "HERO" if e["seat"] == me else f"s{e['seat']}({names[sm[e['seat']]][:8]})"
            amt = e["amount"] if e["action"] in ("raise", "call") else ""
            print(f"     {e['street'][:3]} {who:<18}{e['action']:<6}{amt!s:>5}  pot {e['pot']}")
        elif e["type"] == "hand_end":
            print("   final:", " ".join(e["board"]), "| deltas by seat", e["deltas"], "| revealed", e["revealed"])
