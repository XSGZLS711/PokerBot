"""Loose-aggressive: opens wide, bets and barrels a lot, bluffs often."""
import random
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call


class Lag(Bot):
    def __init__(self):
        self.rng = random.Random()

    def act(self, s):
        pct = pct_of(s.hole)
        r = self.rng.random()
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 7) if pct < 0.50 else (s.check() if s.to_call == 0 else s.fold())
            if pct < 0.10 or (pct < 0.30 and r < 0.35):
                return raise_or_call(s, max(s.min_raise_to, 22))
            return s.call() if pct < 0.28 and s.to_call < 30 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            if cat >= 1 or r < 0.55:
                return raise_or_call(s, int(s.pot * (0.7 if cat >= 1 else 0.6)))
            return s.check()
        if cat >= 2:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.7))
        if cat >= 1 or (r < 0.18):
            return s.call() if pot_odds(s) < 0.45 else s.fold()
        return s.fold()
