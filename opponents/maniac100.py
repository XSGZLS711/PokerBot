"""Modelled on a real scrim opponent: raises every hand first in, but folds to re-raises and big bets."""
import random
from macpoker import Bot
from common import pct_of, category, raise_or_call


class Maniac100(Bot):
    def __init__(self):
        self.rng = random.Random()

    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 6)
            return s.call() if pct < 0.12 and s.to_call < 40 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.7)) if (cat >= 1 or self.rng.random() < 0.55) else s.check()
        if cat >= 2:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.8)) if cat >= 3 else s.call()
        if cat >= 1 and s.to_call <= s.pot * 0.6:
            return s.call()
        return s.fold()
