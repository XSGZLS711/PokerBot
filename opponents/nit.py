"""Tight-passive: plays only premium hands, bets rarely, calls with real hands."""
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call


class Nit(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 6) if pct < 0.09 else (s.check() if s.to_call == 0 else s.fold())
            return s.call() if pct < 0.06 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.6)) if cat >= 2 else s.check()
        if cat >= 3:
            return raise_or_call(s, s.min_raise_to) if cat >= 5 else s.call()
        if cat >= 1 and pot_odds(s) < 0.25:
            return s.call()
        return s.fold()
