"""A chart bot built from the observed profile of the ladder's top bot (see tools/profile_bot.py).

Preflop: raise-or-fold from a position chart, always to 6; 3-bet/4-bet only the top ~5%, call the
top ~12%. Postflop: bet big with strong hands and about 60% of medium hands, never bluff-raise,
call with strong hands, fold the middle. This is a guess at the *behaviour*, not his code.
"""
import random

from macpoker import Bot
from common import pct_of
from fieldlib import post_strength


class JongwonLike(Bot):
    def __init__(self):
        self.rng = random.Random()

    def act(self, s):
        r = self.rng.random()
        pct = pct_of(s.hole)
        if s.street == "preflop":
            level = sum(1 for h in s.history if h[0] == "preflop" and h[2] == "raise")
            behind = s.num_players - 1 - ((s.seat - 3) % s.num_players)
            if level == 0:
                if s.to_call == 0:
                    return s.check()
                limit = 0.20 if behind >= 5 else 0.30 if behind >= 3 else 0.40
                if pct < limit and s.can_raise:
                    return s.raise_to(max(6, s.min_raise_to))
                return s.fold()
            if pct < 0.05 and s.can_raise:
                return s.raise_to(min(s.max_raise_to, max(s.min_raise_to, int(max(s.street_bets) * 3))))
            return s.call() if pct < (0.12 if level == 1 else 0.08) and s.to_call < 60 else s.fold()
        strength = post_strength(s.hole, s.board)  # share of hands we beat
        if s.to_call == 0:
            if strength >= 0.85 or (strength >= 0.50 and r < 0.60 and s.street != "river") or (strength >= 0.70 and r < 0.8):
                size = 0.9 if strength >= 0.85 else 0.7
                return s.raise_to(max(s.min_raise_to, min(s.max_raise_to, int(size * s.pot)))) if s.can_raise else s.check()
            return s.check()
        if strength >= 0.97 and s.can_raise and r < 0.7:
            return s.raise_to(min(s.max_raise_to, max(s.min_raise_to, int(s.current_bet if hasattr(s, "current_bet") else max(s.street_bets)) * 3)))
        if strength >= 0.85:
            return s.call()
        if strength >= 0.55 and r < 0.35:
            return s.call()
        return s.fold()
