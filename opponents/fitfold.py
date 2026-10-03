"""Fit-or-fold: bets when checked to, folds to any raise unless it has a monster."""
from macpoker import Bot
from common import pct_of, category, raise_or_call


class FitFold(Bot):
    def __init__(self):
        self.bet_this_street = {}

    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 6) if pct < 0.28 else (s.check() if not s.to_call else s.fold())
            return s.call() if pct < 0.08 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.6)) if (cat >= 1 or s.street == "flop") else s.check()
        if cat >= 4:
            return s.call()
        if cat >= 1 and s.to_call <= s.pot * 0.4:
            return s.call()
        return s.fold()
