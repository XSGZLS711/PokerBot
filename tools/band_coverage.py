"""Do opponents' actual hands fall inside the preflop range the Brain assigns them?

    .venv/bin/python tools/band_coverage.py data/replays/*.json [--show-misses 8]

For every postflop decision point we look at each live opponent: their preflop line
(raise / call / limp / none), the band [lo, hi] the Brain gave them, and where their true
hand sits (percentile 0 = best hand). Reports coverage and how far outside misses are.
"""
import argparse
import os
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import json  # noqa: E402

from brain.cards import parse_all  # noqa: E402
from brain.oppranges import preflop_actions, preflop_band  # noqa: E402
from brain.policy import Brain  # noqa: E402
from brain.ranges import hand_pct  # noqa: E402
from brain.view import View  # noqa: E402
from replaylib import iter_decisions  # noqa: E402


def line_of(acts, seat):
    mine = acts.get(seat, [])
    if any(a[0] == "raise" for a in mine):
        lvl = [a for a in mine if a[0] == "raise"][-1][1] + 1
        return f"raised (level {min(lvl, 3)})"
    calls = [a for a in mine if a[0] == "call"]
    if calls:
        return "limped" if calls[-1][1] == 0 else "called a raise"
    return "no voluntary action (blind)"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--show-misses", type=int, default=0)
    a = ap.parse_args()
    seen = set()
    rows = defaultdict(list)
    for path in a.paths:
        n = len(json.load(open(path))["hands"][0]["seat_map"])
        for bot in range(n):
            brain = Brain(seed=3)
            for hand, m, event, holes in iter_decisions(path, bot, brain):
                if m["street"] != "flop":
                    continue
                v = View(m)
                acts = preflop_actions(v.history)
                for s in v.opponents:
                    key = (path, bot, hand["hand"], s)
                    if key in seen:
                        continue
                    seen.add(key)
                    stats = brain.tracker.stats[v.players[s]]
                    lo, hi = preflop_band(v, s, stats, acts)
                    a_, b_ = parse_all(holes[str(s)])
                    pct = hand_pct(a_, b_)
                    rows[line_of(acts, s)].append((lo, hi, pct, holes[str(s)], path, hand["hand"]))
    print(f"{'preflop line':<30}{'n':>5}{'inside band':>13}{'mean band':>16}{'mean hand pct':>15}{'misses: below hi (too weak)':>30}")
    for k, lst in sorted(rows.items()):
        inside = sum(1 for lo, hi, p, *_ in lst if lo <= p <= hi)
        weak = sum(1 for lo, hi, p, *_ in lst if p > hi)
        strong = sum(1 for lo, hi, p, *_ in lst if p < lo)
        print(f"{k:<30}{len(lst):>5}{100 * inside / len(lst):>12.0f}%"
              f"{'[%.2f, %.2f]' % (sum(r[0] for r in lst) / len(lst), sum(r[1] for r in lst) / len(lst)):>16}"
              f"{sum(r[2] for r in lst) / len(lst):>15.2f}{weak:>14} weaker, {strong} stronger")
        if a.show_misses:
            misses = [r for r in lst if r[2] > r[1]][: a.show_misses]
            for lo, hi, p, hole, path, hnd in misses:
                print(f"      miss: {' '.join(hole)} pct {p:.2f} > band hi {hi:.2f}")


if __name__ == "__main__":
    main()
