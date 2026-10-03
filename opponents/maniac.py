"""Maniac: raises most hands preflop and fires big bets at every street."""
import random
from macpoker import Bot
from common import pct_of, category, raise_or_call


class Maniac(Bot):
    def __init__(self):
        self.rng = random.Random()

    def act(self, s):
        pct = pct_of(s.hole)
        r = self.rng.random()
        if s.street == "preflop":
            if pct < 0.55 or r < 0.2:
                return raise_or_call(s, max(s.min_raise_to, int(max(s.street_bets) * 3)))
            return s.check() if s.to_call == 0 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.9)) if (cat >= 1 or r < 0.6) else s.check()
        if cat >= 1 or r < 0.4:
            return raise_or_call(s, s.min_raise_to + int(s.pot))
        return s.fold()
