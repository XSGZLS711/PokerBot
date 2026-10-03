"""Push-or-fold: shoves a fixed preflop range, folds the rest; plays any flop it sees by calling."""
from macpoker import Bot
from common import pct_of, category


class Shover(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        if s.street == "preflop":
            if pct < 0.18 and s.can_raise:
                return s.all_in()
            if s.to_call == 0:
                return s.check()
            return s.call() if pct < 0.10 else s.fold()
        cat = category(s.hole, s.board)
        if s.to_call == 0:
            return s.all_in() if cat >= 3 and s.can_raise else s.check()
        return s.call() if cat >= 2 else s.fold()
