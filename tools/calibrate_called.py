"""When a postflop raise gets called, is the Brain's predicted equity right?

For every postflop raise by any bot (heads-up against one live opponent) where that opponent
CONTINUED (called or re-raised), compare
  predicted - our equity vs his range, weighted by how likely each hand is to continue
              (using the learned response model)
  true      - the raiser's actual equity against his actual hand
A positive gap means raises are worth less than the model thinks (the players who continue are
stronger than predicted).
"""
import argparse
import json
import os
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.environ.get("BOT_DIR") or os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import numpy as np  # noqa: E402

from brain.cards import parse_all  # noqa: E402
from brain.engine import showdown_share, simulate  # noqa: E402
from brain.policy import Brain  # noqa: E402
from brain.postflop import opponent_pools  # noqa: E402
from brain.response import fold_probability  # noqa: E402
from brain.view import View  # noqa: E402
from calibrate import true_equity  # noqa: E402
from replaylib import iter_decisions  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--rows", type=int, default=2500)
    a = ap.parse_args()
    out = defaultdict(list)
    for path in a.paths:
        events = json.load(open(path))["hands"]
        n = len(events[0]["seat_map"])
        # who continued after each raise: build {(hand, event index) -> continued?}
        for bot in range(n):
            brain = Brain(seed=3)
            for hand, m, event, holes in iter_decisions(path, bot, brain):
                if m["street"] == "preflop" or event["action"] != "raise":
                    continue
                v = View(m)
                if len(v.opponents) != 1:
                    continue
                villain = v.opponents[0]
                # did the villain continue? find his next action on this street after our raise
                h = next(x for x in events if x["hand"] == hand["hand"])
                seq = [e for e in h["events"] if e["type"] == "action"]
                idx = next(i for i, e in enumerate(seq) if e is event or e == event)
                nxt = next((e for e in seq[idx + 1:] if e["seat"] == villain and e["street"] == m["street"]), None)
                if nxt is None or nxt["action"] == "fold":
                    continue
                pools = opponent_pools(v, brain.tracker, brain.rng, [villain])
                sim = simulate(brain.rng, v.hole, v.board, pools, a.rows)
                owed = min(max(event["amount"] - v.street_bets[villain], 0), v.stacks[villain])
                pot_after = v.pot + (event["amount"] - v.my_bet)
                ratio = owed / max(pot_after - owed, 1.0)
                tend = brain.tracker.stats[v.players[villain]].fold_to_bet()
                w = 1.0 - fold_probability(ratio, sim.pct[:, 0], tend)
                share = showdown_share(sim.hero, sim.opp, np.ones(sim.opp.shape, dtype=bool))
                pred = float((share * w).sum() / max(w.sum(), 1e-9))
                truth = true_equity(v.hole, v.board, [parse_all(holes[str(villain)])], 500)
                added = event["amount"] - v.my_bet
                commit = added / max(v.my_stack, 1)
                for lab in ("all raises", f"street={m['street']}", "commits >=40% of stack" if commit >= 0.4 else "commits <40% of stack",
                            "over a bet" if v.to_call > 0 else "bet when checked to"):
                    out[lab].append((pred, truth))
    print(f"{'situation':<28}{'n':>5}{'predicted':>11}{'true':>8}{'gap':>8}")
    for lab in sorted(out, key=lambda s: (s != "all raises", s)):
        arr = np.array(out[lab])
        se = (arr[:, 0] - arr[:, 1]).std() / np.sqrt(len(arr))
        print(f"{lab:<28}{len(arr):>5}{arr[:, 0].mean():>11.3f}{arr[:, 1].mean():>8.3f}{arr[:, 0].mean() - arr[:, 1].mean():>+8.3f} +-{se:.3f}")


if __name__ == "__main__":
    main()
