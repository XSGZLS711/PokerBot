"""Leak finder: play sets and break results down by situation for one bot.

    .venv/bin/python tools/analyze.py bot/main.py opponents/lag.py opponents/tag.py ... --seeds 30

The first bot listed is the one analysed. For it (and, for comparison, every
other seat) we print VPIP / PFR / aggression and the total chips won in hands
grouped by what the bot did (preflop action line and final street reached).
"""
import argparse
import os
import sys
from collections import defaultdict

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bots", nargs="+")
    ap.add_argument("--seeds", type=int, default=30)
    ap.add_argument("--deals", type=int, default=100)
    a = ap.parse_args()

    from macpoker.cli import resolve_bot
    from macpoker.match import MatchConfig, play_set
    from macpoker.transport import InProcessTransport

    specs = [s if s.startswith("house:") else os.path.abspath(s) for s in a.bots]
    n = len(specs)
    names = [os.path.basename(s) for s in specs]
    stat = [defaultdict(float) for _ in range(n)]
    line = [defaultdict(lambda: [0, 0.0]) for _ in range(n)]  # key -> [hands, chips]

    for seed in range(1, a.seeds + 1):
        cfg = MatchConfig(seats=n, deals=a.deals, seed=str(seed))
        results = play_set(cfg, lambda k: [InProcessTransport(resolve_bot(s), name=s) for s in specs])
        for r in results:
            for h in r.hands:
                seat_map = h["seat_map"]  # seat -> bot
                bot_seat = {b: s for s, b in enumerate(seat_map)}
                ev = [e for e in h["events"] if e["type"] == "action"]
                pre = [e for e in ev if e["street"] == "preflop"]
                raises_pre = 0
                seen = set()
                for e in pre:
                    b = seat_map[e["seat"]]
                    stat[b]["pre_n"] += 0
                    if b not in seen:
                        seen.add(b)
                        stat[b]["pre_hands"] += 1
                    if e["action"] in ("call", "raise"):
                        stat[b]["vpip_set_%d" % h["hand"]] = 1
                    if e["action"] == "raise":
                        stat[b]["pfr_set_%d" % h["hand"]] = 1
                for b in range(n):
                    stat[b]["hands"] += 1
                # voluntary flags per hand
                acts_by_bot = defaultdict(list)
                for e in ev:
                    acts_by_bot[seat_map[e["seat"]]].append(e)
                for b in range(n):
                    mine = acts_by_bot.get(b, [])
                    vp = any(e["street"] == "preflop" and e["action"] in ("call", "raise") for e in mine)
                    pf = any(e["street"] == "preflop" and e["action"] == "raise" for e in mine)
                    stat[b]["vpip"] += vp
                    stat[b]["pfr"] += pf
                    post = [e for e in mine if e["street"] != "preflop"]
                    stat[b]["post_raise"] += sum(e["action"] == "raise" for e in post)
                    stat[b]["post_call"] += sum(e["action"] == "call" for e in post)
                    delta = h["deltas_by_bot"][b]
                    folded_pre = any(e["action"] == "fold" and e["street"] == "preflop" for e in mine)
                    saw_flop = any(e["type"] == "street" for e in h["events"]) and not folded_pre and (vp or True)
                    # classify the hand by hero's line
                    pre_acts = [e["action"] for e in mine if e["street"] == "preflop"]
                    last = mine[-1]["action"] if mine else "none"
                    key = ("fold-pre" if folded_pre else
                           "raise-pre" if pf else
                           "call-pre" if vp else "checked-bb")
                    line[b][key][0] += 1
                    line[b][key][1] += delta
                    if not folded_pre:
                        fold_post = any(e["action"] == "fold" for e in post)
                        k2 = key + (" / folded-post" if fold_post else " / showdown-or-win")
                        line[b][k2][0] += 1
                        line[b][k2][1] += delta

    for b in range(n):
        s = stat[b]
        hands = s["hands"]
        agg = s["post_raise"] / max(1, s["post_call"])
        print(f"\n== {names[b]}: VPIP {100*s['vpip']/hands:.0f}%  PFR {100*s['pfr']/hands:.0f}%  postflop raise/call {agg:.2f}")
        if b == 0:
            print(f"{'situation':<46}{'hands':>7}{'chips':>9}{'chips/hand':>11}")
            for k in sorted(line[b]):
                c, t = line[b][k]
                print(f"{k:<46}{c:>7}{t:>+9.0f}{t/max(c,1):>11.2f}")


if __name__ == "__main__":
    main()
