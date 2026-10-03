"""Donk-bettor: leads out with a small bet on every street, folds to raises without a hand."""
from macpoker import Bot
from common import pct_of, category, raise_or_call


class Donker(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 5) if pct < 0.3 else (s.check() if not s.to_call else s.fold())
            return s.call() if pct < 0.12 and s.to_call < 25 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return raise_or_call(s, max(2, int(s.pot * 0.33)))
        if s.to_call > s.pot * 0.35 and cat < 2:
            return s.fold()
        return s.call()
