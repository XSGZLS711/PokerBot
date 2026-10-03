"""Calling station: calls almost everything, rarely raises, never bluffs."""
from macpoker import Bot
from common import pct_of, category, raise_or_call


class Station(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call == 0:
                return s.check()
            return s.call() if pct < 0.65 and s.to_call < 40 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.5)) if cat >= 3 else s.check()
        return s.call() if cat >= 1 or s.to_call <= s.pot * 0.5 else s.fold()
