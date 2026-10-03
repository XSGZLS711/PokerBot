"""Is the opponent-range model calibrated on real games?

For each postflop decision of every bot in the given replays, compare
  model equity  - our equity vs the ranges the Brain infers for the live opponents
  true equity   - the bot's hand against the opponents' ACTUAL hole cards (known from the replay)
Averaged over many decisions these should match; a positive gap means the model is too
optimistic (it thinks opponents are weaker than they are), a negative gap too pessimistic.

    .venv/bin/python tools/calibrate.py data/replays/*.json [--set k=v,...]
"""
import argparse
import os
import sys
from collections import defaultdict

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.environ.get("BOT_DIR") or os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

import numpy as np  # noqa: E402

from brain.cards import parse_all  # noqa: E402
from brain.evalnp import evaluate  # noqa: E402
from brain.policy import Brain  # noqa: E402
from brain.postflop import opponent_pools  # noqa: E402
from brain.engine import simulate, showdown_share  # noqa: E402
from brain.view import View  # noqa: E402
from replaylib import iter_decisions  # noqa: E402

rng = np.random.default_rng(5)


def true_equity(hero, board, opp_hands, n=600):
    """Hero's share against the opponents' actual hands over random board completions."""
    board = np.asarray(board, dtype=np.int64)
    known = list(hero) + list(board) + [c for h in opp_hands for c in h]
    need = 5 - len(board)
    if need:
        keys = rng.random((n, 52))
        keys[:, known] = 2.0
        run = np.argsort(keys, axis=1)[:, :need]
        full = np.concatenate([np.tile(board, (n, 1)), run], axis=1)
    else:
        n = 1
        full = board[None, :]
    mine = evaluate(np.concatenate([np.tile(hero, (n, 1)), full], axis=1))
    opp = np.stack([evaluate(np.concatenate([np.tile(h, (n, 1)), full], axis=1)) for h in opp_hands], axis=1)
    return float(showdown_share(mine, opp, np.ones(opp.shape, dtype=bool)).mean())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    ap.add_argument("--rows", type=int, default=2500)
    ap.add_argument("--brief", action="store_true", help="print one summary line (for parameter comparisons)")
    a = ap.parse_args()

    groups = defaultdict(list)  # label -> [(model, true)]
    for path in a.paths:
        n = len(__import__("json").load(open(path))["hands"][0]["seat_map"])
        for bot in range(n):
            brain = Brain(seed=3)
            for hand, m, event, holes in iter_decisions(path, bot, brain):
                if m["street"] == "preflop":
                    continue
                v = View(m)
                seats = v.opponents
                if not seats:
                    continue
                pools = opponent_pools(v, brain.tracker, brain.rng, seats)
                sim = simulate(brain.rng, v.hole, v.board, pools, a.rows)
                model = float(showdown_share(sim.hero, sim.opp, np.ones(sim.opp.shape, dtype=bool)).mean())
                opp_hands = [parse_all(holes[str(s)]) for s in seats]
                truth = true_equity(v.hole, v.board, opp_hands)
                facing = v.to_call > 0
                bets = sum(1 for h_ in v.history if h_[0] == v.street and h_[2] == "raise")
                label_sets = [
                    "all",
                    f"street={v.street}",
                    "facing a bet" if facing else "checked to / first to act",
                    f"opponents={min(len(seats), 3)}",
                ]
                if facing:
                    ratio = v.to_call / max(1, v.pot - v.to_call)
                    label_sets.append("facing bet <=0.5 pot" if ratio <= 0.5 else
                                      "facing bet 0.5-1 pot" if ratio <= 1.0 else "facing bet >1 pot")
                prior_bets = sum(1 for h_ in v.history if h_[0] != "preflop" and h_[2] == "raise")
                label_sets.append(f"bets so far this hand={min(prior_bets, 3)}")
                for lab in label_sets:
                    groups[lab].append((model, truth))

    if a.brief:
        def g(lab):
            x = np.array(groups[lab])
            return x[:, 0].mean() - x[:, 1].mean()
        arr = np.array(groups["all"])
        print(f"all gap {g('all'):+.3f} brier {((arr[:, 0] - arr[:, 1]) ** 2).mean():.4f} | "
              f"small bets {g('facing bet <=0.5 pot'):+.3f}  mid {g('facing bet 0.5-1 pot'):+.3f}  big {g('facing bet >1 pot'):+.3f} | "
              f"flop {g('street=flop'):+.3f} turn {g('street=turn'):+.3f} river {g('street=river'):+.3f} | unbet {g('bets so far this hand=0'):+.3f}")
        return
    print(f"{'situation':<34}{'n':>6}{'model eq':>10}{'true eq':>9}{'gap':>8}   (gap>0: model too optimistic)")
    for lab in sorted(groups, key=lambda s: (s != "all", s)):
        arr = np.array(groups[lab])
        gap = arr[:, 0].mean() - arr[:, 1].mean()
        se = (arr[:, 0] - arr[:, 1]).std() / np.sqrt(len(arr))
        print(f"{lab:<34}{len(arr):>6}{arr[:, 0].mean():>10.3f}{arr[:, 1].mean():>9.3f}{gap:>+8.3f}  +-{se:.3f}")


if __name__ == "__main__":
    main()
