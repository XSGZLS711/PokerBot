"""Random bluffer: fires big bets at random regardless of hand, gives up to heat."""
import random
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call


class Bluffer(Bot):
    def __init__(self):
        self.rng = random.Random()

    def act(self, s):
        pct = pct_of(s.hole)
        r = self.rng.random()
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 8) if (pct < 0.35 or r < 0.15) else (s.check() if s.to_call == 0 else s.fold())
            return s.call() if pct < 0.14 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            if r < 0.5 or cat >= 2:
                return raise_or_call(s, int(s.pot * 0.75))
            return s.check()
        if cat >= 3:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.5)) if cat >= 4 else s.call()
        if cat >= 1 and pot_odds(s) < 0.30:
            return s.call()
        return s.fold()
