"""Trapper: slowplays strong hands (calls/checks), springs big raises on later streets."""
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call


class Trapper(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if pct < 0.04:
                return s.call() if s.to_call <= 2 else raise_or_call(s, max(s.min_raise_to, max(s.street_bets) * 3))
            if s.to_call <= 2:
                return s.call() if pct < 0.25 else (s.check() if not s.to_call else s.fold())
            return s.call() if pct < 0.1 and s.to_call < 20 else s.fold()
        cat = category(s.hole, s.board)
        if cat >= 3:
            if s.street == "flop":
                return s.call() if s.to_call else s.check()
            return raise_or_call(s, s.min_raise_to + int(s.pot * 1.0))
        if s.to_call == 0:
            return s.check()
        return s.call() if cat >= 1 and pot_odds(s) < 0.3 else s.fold()
