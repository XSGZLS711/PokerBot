"""Tight-aggressive heuristic bot: position-agnostic ranges, value bets, c-bets."""
from macpoker import Bot
from common import pct_of, category, pot_odds, raise_or_call, top_pair_or_better


class Tag(Bot):
    def act(self, s):
        pct = pct_of(s.hole)
        live = s.players_in_hand
        if s.street == "preflop":
            if s.to_call <= 2:
                return raise_or_call(s, 6) if pct < 0.22 else (s.check() if s.to_call == 0 else s.fold())
            if pct < 0.04:
                return raise_or_call(s, max(s.min_raise_to, max(s.street_bets) * 3))
            return s.call() if pct < 0.12 and s.to_call < 25 else s.fold()
        cat = category(s.hole, s.board)
        strong = cat >= 2 or top_pair_or_better(s.hole, s.board)
        if s.to_call == 0:
            bet = int(s.pot * (0.66 if cat >= 2 else 0.5))
            return raise_or_call(s, bet) if (strong and (live <= 3 or cat >= 2)) else s.check()
        if cat >= 4:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.5))
        if strong and pot_odds(s) < 0.4:
            return s.call()
        return s.fold()
