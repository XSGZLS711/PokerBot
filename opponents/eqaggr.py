"""Aggressive equity bot: bets/raises whenever equity vs random beats a low bar."""
from macpoker import Bot
from common import mc_equity, pot_odds, raise_or_call


class EqAggr(Bot):
    def act(self, s):
        opp = max(1, s.players_in_hand - 1)
        eq = mc_equity(s.hole, s.board, opp, 200)
        fair = 1.0 / (opp + 1)
        if s.to_call == 0:
            if eq > fair * 1.25:
                return raise_or_call(s, int(s.pot * 0.75) + 2)
            return s.check()
        if eq > fair * 1.7:
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.8))
        if eq > pot_odds(s) + 0.02:
            return s.call()
        return s.fold()
