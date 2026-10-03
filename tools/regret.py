"""Judge call/fold decisions on real games using hindsight (everyone's hole cards are known).

For each postflop decision where a bot faced a bet we let our Brain choose from that bot's seat,
then price the options with the hero's TRUE equity against the opponents' ACTUAL hands:
    EV(call) = equity * (pot + call) - call        EV(fold) = 0
and report how many chips per decision were lost to wrong folds / wrong calls.

    POKERBOT_TUNE="band_widen=2" .venv/bin/python tools/regret.py data/replays/*.json
"""
import argparse
import json
import os
import sys

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.environ.get("BOT_DIR") or os.path.join(ROOT, "bot"))
sys.path.insert(0, os.path.join(ROOT, "tools"))

from calibrate import true_equity  # noqa: E402
from brain.cards import parse_all  # noqa: E402
from brain.policy import Brain  # noqa: E402
from brain.view import View  # noqa: E402
from replaylib import iter_decisions  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("paths", nargs="+")
    a = ap.parse_args()
    n_dec = chips_wrong_fold = chips_wrong_call = 0
    folds = calls = raises = wf = wc = 0
    total_ev = 0.0
    for path in a.paths:
        n = len(json.load(open(path))["hands"][0]["seat_map"])
        for bot in range(n):
            brain = Brain(seed=3)
            for hand, m, event, holes in iter_decisions(path, bot, brain):
                v = View(m)
                if m["street"] == "preflop" or m["to_call"] <= 0 or not v.opponents:
                    action = brain.act(m)  # keep the brain's own bookkeeping consistent
                    continue
                action = brain.act(m)
                opp_hands = [parse_all(holes[str(s)]) for s in v.opponents]
                eq = true_equity(v.hole, v.board, opp_hands, 500)
                call = min(m["to_call"], v.my_stack)
                ev_call = eq * (m["pot"] + call) - call
                n_dec += 1
                kind = action[0]
                if kind == "fold":
                    folds += 1
                    if ev_call > 0:
                        wf += 1
                        chips_wrong_fold += ev_call
                elif kind == "call":
                    calls += 1
                    total_ev += ev_call
                    if ev_call < 0:
                        wc += 1
                        chips_wrong_call += -ev_call
                else:
                    raises += 1
    print(f"decisions facing a bet: {n_dec}  (fold {folds}, call {calls}, raise {raises})")
    print(f"  wrong folds {wf}: lost {chips_wrong_fold:6.0f} chips   wrong calls {wc}: lost {chips_wrong_call:6.0f} chips   "
          f"-> total regret {chips_wrong_fold + chips_wrong_call:6.0f} chips ({(chips_wrong_fold + chips_wrong_call) / max(n_dec, 1):.2f}/decision)")


if __name__ == "__main__":
    main()
