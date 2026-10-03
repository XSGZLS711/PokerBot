"""Modelled on a real scrim opponent: plays ~7% of hands, then bets/raises hard and never folds a pair."""
from macpoker import Bot
from common import pct_of, category, top_pair_or_better, raise_or_call


class SuperNit(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 5) if pct < 0.065 else (s.check() if s.to_call == 0 else s.fold())
            if pct < 0.03:
                return raise_or_call(s, max(s.min_raise_to, max(s.street_bets) * 3))
            return s.call() if pct < 0.07 and s.to_call < 30 else s.fold()
        cat = category(s.hole, s.board)
        made = cat >= 1 and top_pair_or_better(s.hole, s.board) or cat >= 2
        if s.to_call == 0:
            return raise_or_call(s, int(s.pot * 0.65)) if made else (raise_or_call(s, int(s.pot * 0.5)) if s.street == "flop" else s.check())
        if cat >= 2:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.8))
        return s.call() if made else s.fold()
