"""Min-raiser: wants every pot raised, min-raises over everything, calls min-raises."""
from macpoker import Bot
from common import pct_of, category, pot_odds


class MinRaiser(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        cat = category(s.hole, s.board) if s.board else 0
        if s.street == "preflop":
            if pct < 0.45 and s.can_raise:
                return s.raise_to(s.min_raise_to)
            return s.call() if s.to_call and pct < 0.6 else (s.check() if not s.to_call else s.fold())
        if s.can_raise and (cat >= 1 or s.to_call == 0):
            return s.raise_to(s.min_raise_to)
        if s.to_call == 0:
            return s.check()
        return s.call() if pot_odds(s) < 0.3 else s.fold()
