"""Scenario tests: situations with a clearly right answer for the decision engine."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "bot"))

from brain.policy import Brain  # noqa: E402


def make_brain(n=5, button=0, seat=3):
    b = Brain(seed=1)
    b.on_match_start({"player": seat, "num_players": n, "num_hands": 100, "blinds": [1, 2]})
    b.on_hand_start({"hand": 0, "seat": seat, "button": button, "stacks": [200] * n,
                     "hole": [], "players": list(range(n))})
    return b


def msg(hole, board, pot, to_call, street, seat=3, n=5, history=(), street_bets=None, folded=None,
        stacks=None, min_raise_to=None, button=0):
    stacks = stacks or [200] * n
    street_bets = street_bets or [0] * n
    cur = max(street_bets)
    return {
        "type": "act", "hand": 0, "seat": seat, "street": street, "board": board, "hole": hole,
        "pot": pot, "to_call": to_call, "min_raise_to": min_raise_to or max(cur * 2, 2),
        "max_raise_to": stacks[seat] + street_bets[seat], "can_raise": True, "stacks": stacks,
        "street_bets": street_bets, "folded": folded or [False] * n, "button": button,
        "history": [list(h) for h in history], "clock_ms": 30000, "players": list(range(n)),
    }


def heads_up_folded(n=5, keep=(3, 4)):
    return [s not in keep for s in range(n)]


def test_nut_flush_bets_when_checked_to():
    b = make_brain()
    m = msg(["Ah", "Kh"], ["Qh", "7h", "2h"], 20, 0, "flop", seat=4, folded=heads_up_folded(), stacks=[200] * 5)
    assert b.act(m)[0] == "raise"


def test_air_folds_to_pot_size_bet():
    b = make_brain()
    bets = [0, 0, 0, 20, 0]
    m = msg(["7c", "2d"], ["Ks", "Qs", "Jh"], 40, 20, "flop", seat=4, folded=heads_up_folded(),
            street_bets=bets, history=[("flop", 3, "raise", 20)], stacks=[200, 200, 200, 180, 200])
    assert b.act(m) == ("fold",)


def test_strong_hand_never_folds_to_small_bet():
    b = make_brain()
    bets = [0, 0, 0, 4, 0]
    m = msg(["As", "Ac"], ["Ks", "7d", "2c"], 40, 4, "flop", seat=4, folded=heads_up_folded(),
            street_bets=bets, history=[("flop", 3, "raise", 4)], stacks=[200, 200, 200, 196, 200])
    assert b.act(m)[0] in ("call", "raise")


def test_good_pot_odds_with_a_draw_calls():
    b = make_brain()
    bets = [0, 0, 0, 6, 0]
    m = msg(["Ah", "5h"], ["Kh", "9h", "2c"], 60, 6, "flop", seat=4, folded=heads_up_folded(),
            street_bets=bets, history=[("flop", 3, "raise", 6)], stacks=[200, 200, 200, 194, 200])
    assert b.act(m)[0] in ("call", "raise")  # nut flush draw getting 11:1


def test_check_not_fold_when_free():
    b = make_brain()
    m = msg(["7c", "2d"], ["Ks", "Qs", "Jh"], 20, 0, "flop", seat=4, folded=heads_up_folded())
    assert b.act(m)[0] in ("check", "raise")


def test_preflop_premium_raises_and_trash_folds():
    b = make_brain()
    aa = msg(["As", "Ah"], [], 3, 2, "preflop", seat=3, street_bets=[0, 1, 2, 0, 0], min_raise_to=4)
    assert b.act(aa)[0] == "raise"
    trash = msg(["7c", "2d"], [], 3, 2, "preflop", seat=3, street_bets=[0, 1, 2, 0, 0], min_raise_to=4)
    assert b.act(trash) == ("fold",)


def test_big_blind_checks_option():
    b = make_brain(seat=2)
    m = msg(["7c", "2d"], [], 3, 0, "preflop", seat=2, street_bets=[0, 2, 2, 0, 0], min_raise_to=4,
            history=[("preflop", 3, "fold", 0), ("preflop", 4, "fold", 0), ("preflop", 0, "fold", 0), ("preflop", 1, "call", 1)])
    assert b.act(m) == ("check",)


def test_calls_a_shove_with_a_big_hand_but_not_with_trash():
    b = make_brain()
    hist = [("preflop", 4, "raise", 200)]
    base = dict(pot=203, to_call=198, street="preflop", seat=2, street_bets=[0, 0, 2, 0, 200],
                folded=[True, True, False, True, False], history=hist, min_raise_to=400)
    assert b.act(msg(["As", "Ah"], [], **base))[0] in ("call", "raise")
    assert b.act(msg(["7c", "2d"], [], **base)) == ("fold",)


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok", name)
