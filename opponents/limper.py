"""Passive limper: limps and calls with many hands, bets small only with real hands."""
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call


class Limper(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call == 0:
                return s.check()
            if s.to_call <= 2:
                return s.call() if pct < 0.60 else s.fold()
            return s.call() if pct < 0.15 and s.to_call < 30 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, max(2, int(s.pot * 0.25))) if cat >= 2 else s.check()
        if cat >= 2 or (cat >= 1 and pot_odds(s) < 0.3):
            return s.call()
        return s.fold()
