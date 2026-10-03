"""Unit tests for the stats tracker and range helpers (no SDK needed)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))

from brain.cards import parse  # noqa: E402
from brain.params import P  # noqa: E402
from brain.oppranges import preflop_band, preflop_actions, bet_sizes, size_multiplier  # noqa: E402
from brain.ranges import hand_pct  # noqa: E402
from brain.tracker import HandTracker  # noqa: E402
from brain.view import View  # noqa: E402


def start(tr, players=(0, 1, 2, 3, 4), button=0):
    n = len(players)
    tr.start_match({"blinds": [1, 2], "num_hands": 100})
    tr.start_hand({"stacks": [200] * n, "players": list(players), "button": button})


def act(tr, seat, kind, amount=0, street="preflop", pot=0):
    tr.record_action({"seat": seat, "action": kind, "amount": amount, "street": street, "pot": pot})


def test_preflop_counters_and_state():
    tr = HandTracker()
    start(tr)
    # UTG (seat 3) raises to 6, CO (4) calls, button (0) folds, SB (1) folds, BB (2) calls
    act(tr, 3, "raise", 6)
    act(tr, 4, "call", 6)
    act(tr, 0, "fold")
    act(tr, 1, "fold")
    act(tr, 2, "call", 4)
    s3, s4, s2 = tr.stats[3], tr.stats[4], tr.stats[2]
    assert (s3.open_opp, s3.open_raise, s3.pfr, s3.vpip) == (1, 1, 1, 1)
    assert (s4.vs_opp, s4.vs_call, s4.vpip, s4.pfr) == (1, 1, 1, 0)
    assert tr.stats[0].vs_fold == 1 and tr.stats[1].vs_fold == 1
    assert tr.cur_bet == 6 and tr.bets[2] == 6 and tr.raises == 1


def test_postflop_facing_bet_counters():
    tr = HandTracker()
    start(tr)
    tr.new_street("flop")
    act(tr, 1, "raise", 10, "flop", pot=16)  # opening bet
    act(tr, 2, "fold", 0, "flop")
    assert tr.stats[1].bet_opp == 1 and tr.stats[1].bet == 1
    assert tr.stats[2].vsbet_opp == 1 and tr.stats[2].vsbet_fold == 1


def test_smoothed_rates_start_at_prior_and_move():
    tr = HandTracker()
    start(tr)
    assert abs(tr.stats[0].fold_to_bet() - P["prior_fold_bet"]) < 1e-9
    for _ in range(30):
        tr.stats[0].vsbet_opp += 1
        tr.stats[0].vsbet_fold += 1
    assert tr.stats[0].fold_to_bet() > 0.8


def _view(history, button=0, n=5):
    return View({
        "hand": 0, "seat": 2, "players": list(range(n)), "street": "preflop", "board": [],
        "hole": ["As", "Kd"], "pot": 9, "to_call": 4, "min_raise_to": 10, "max_raise_to": 200,
        "can_raise": True, "stacks": [200] * n, "street_bets": [0] * n, "folded": [False] * n,
        "button": button, "history": history, "clock_ms": 30000,
    })


def test_preflop_band_for_raiser_and_caller():
    tr = HandTracker()
    start(tr)
    v = _view([["preflop", 3, "raise", 6], ["preflop", 4, "call", 6]])
    lo, hi = preflop_band(v, 3, tr.stats[3])
    assert lo == 0.0 and 0.04 <= hi <= 0.95
    lo, hi = preflop_band(v, 4, tr.stats[4])
    assert lo > 0.0 and hi > lo
    assert preflop_band(v, 0, tr.stats[0]) == (0.0, 1.0)  # has not acted


def test_bet_sizes_replay():
    v = _view([["preflop", 3, "raise", 6], ["preflop", 4, "call", 6], ["flop", 1, "raise", 10]])
    sizes = bet_sizes(v, 1, 2)
    assert sizes[0] == (3, 6)          # open to 6 into 3 of blinds
    assert sizes[1] == (9, 6)          # call 6
    assert sizes[2] == (15, 10)        # flop bet of 10 into 15
    assert size_multiplier(0.2) > 1 > size_multiplier(2.0)


def test_hand_pct_ordering():
    aa = hand_pct(parse("As"), parse("Ah"))
    ak = hand_pct(parse("As"), parse("Kh"))
    junk = hand_pct(parse("7s"), parse("2h"))
    assert aa < ak < junk and aa < 0.01 and junk > 0.9


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
