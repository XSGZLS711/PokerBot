"""Rule-based 'chart' bot: position chart to open, always c-bets, gives up unless it hits."""
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call, top_pair_or_better


class ChartBot(Bot):
    def __init__(self):
        self.was_aggressor = False

    def on_hand_start(self, info):
        self.was_aggressor = False

    def act(self, s):
        pct = pct_of(s.hole)
        late = s.seat in (0, 1) or (s.seat == s.num_players - 1)
        if s.street == "preflop":
            if s.to_call <= 2:
                if pct < (0.30 if late else 0.17):
                    self.was_aggressor = True
                    return raise_or_call(s, 7)
                return s.check() if s.to_call == 0 else s.fold()
            if pct < 0.05:
                self.was_aggressor = True
                return raise_or_call(s, max(s.min_raise_to, max(s.street_bets) * 3))
            return s.call() if pct < 0.10 and s.to_call < 25 else s.fold()
        cat = category(s.hole, s.board)
        made = cat >= 2 or top_pair_or_better(s.hole, s.board)
        if s.to_call == 0:
            if s.street == "flop" and self.was_aggressor:
                return raise_or_call(s, int(s.pot * 0.6))
            return raise_or_call(s, int(s.pot * 0.6)) if made else s.check()
        if cat >= 3:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.5)) if cat >= 4 else s.call()
        if made and pot_odds(s) < 0.35:
            return s.call()
        return s.fold()
