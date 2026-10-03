"""'Typical strong student bot': Monte Carlo equity vs random hands + pot odds."""
from macpoker import Bot
from common import mc_equity, pot_odds, raise_or_call


class EquityBot(Bot):
    def act(self, s):
        opp = max(1, s.players_in_hand - 1)
        eq = mc_equity(s.hole, s.board, opp, 240)
        need = pot_odds(s)
        fair = 1.0 / (opp + 1)
        if s.to_call == 0:
            if eq > fair * 1.55:
                return raise_or_call(s, int(s.pot * 0.65) + 2)
            return s.check()
        if eq > max(fair * 2.0, 0.62):
            return raise_or_call(s, s.min_raise_to + int(s.pot * 0.6))
        if eq > need + 0.05:
            return s.call()
        return s.fold()
