"""Opponent statistics and per-hand bookkeeping.

The engine tells us every public action together with a seat -> player-id
map. Player ids are fixed for the whole game (and only that game: each game
is a fresh process), so we accumulate simple frequency stats per id and turn
them into smoothed rates. Smoothing pulls a rate towards a prior built from
what typical bots do, so a player we have barely seen is treated as average.
"""

from collections import defaultdict

from .params import P


def smoothed(num, den, prior, weight):
    """Rate num/den shrunk towards `prior` as if `weight` prior samples existed."""
    return (num + prior * weight) / (den + weight)


class Stats:
    """Counters for one opponent and the rates derived from them."""

    __slots__ = (
        "hands", "pre_hands", "vpip", "pfr",
        "open_opp", "open_raise",
        "vs_opp", "vs_fold", "vs_call", "vs_raise",
        "bet_opp", "bet", "bet_ratio_sum",
        "vsbet_opp", "vsbet_fold", "vsbet_call", "vsbet_raise",
        "showdowns", "shove_pre",
        "r3_opp", "r3_fold",
    )

    def __init__(self):
        for name in self.__slots__:
            setattr(self, name, 0)

    # -- preflop --
    def vpip_rate(self):
        return smoothed(self.vpip, self.pre_hands, P["prior_vpip"], 6)

    def open_rate(self):
        """How often they raise when nobody has raised yet."""
        return smoothed(self.open_raise, self.open_opp, P["prior_open"], 6)

    def threebet_rate(self):
        """How often they re-raise when facing a raise."""
        return smoothed(self.vs_raise, self.vs_opp, P["prior_3bet"], 8)

    def fold_to_raise_pre(self):
        return smoothed(self.vs_fold, self.vs_opp, P["prior_fold_pre"], 6)

    def fold_to_3bet(self):
        """How often a player who opened folds when someone re-raises him."""
        return smoothed(self.r3_fold, self.r3_opp, 0.55, 4)

    # -- postflop --
    def bet_rate(self):
        """How often they bet when checked to."""
        return smoothed(self.bet, self.bet_opp, P["prior_bet"], 6)

    def fold_to_bet(self):
        return smoothed(self.vsbet_fold, self.vsbet_opp, P["prior_fold_bet"], 6)

    def raise_vs_bet(self):
        return smoothed(self.vsbet_raise, self.vsbet_opp, 0.10, 6)

    def bet_size(self):
        """Average bet as a fraction of the pot."""
        return smoothed(self.bet_ratio_sum, self.bet, 0.6, 3)


class HandTracker:
    """Public-information bookkeeping for the hand in progress, plus stats."""

    def __init__(self):
        self.stats = defaultdict(Stats)
        self.sb = 1
        self.bb = 2
        self.num_hands = 100
        self.start_hand(None)

    # -- lifecycle --
    def start_match(self, info):
        blinds = info.get("blinds", [1, 2])
        self.sb, self.bb = blinds[0], blinds[1]
        self.num_hands = info.get("num_hands", 100)

    def start_hand(self, info):
        if info is None:
            self.n = 0
            self.players = []
            self.button = 0
            self.bets = []
            self.alive = []
            self.cur_bet = 0
            self.raises = 0
            self.street = "preflop"
            self.pre_seen = set()
            self.vpip_done = set()
            self.pfr_done = set()
            self.raisers = set()
            self.sb_seat = self.bb_seat = 0
            return
        self.n = len(info["stacks"])
        self.players = info["players"]
        self.button = info["button"]
        self.street = "preflop"
        self.raises = 0
        self.pre_seen = set()
        self.vpip_done = set()
        self.pfr_done = set()
        self.raisers = set()  # player ids who have raised this hand
        self.alive = [True] * self.n
        if self.n == 2:
            self.sb_seat, self.bb_seat = self.button, (self.button + 1) % 2
        else:
            self.sb_seat, self.bb_seat = (self.button + 1) % self.n, (self.button + 2) % self.n
        self.bets = [0] * self.n
        self.bets[self.sb_seat] = self.sb
        self.bets[self.bb_seat] = self.bb
        self.cur_bet = self.bb
        for pid in self.players:
            self.stats[pid].hands += 1

    def new_street(self, street):
        self.street = street
        self.bets = [0] * self.n
        self.cur_bet = 0

    # -- events --
    def record_action(self, ev):
        seat = ev["seat"]
        kind = ev["action"]
        amount = ev["amount"]
        pid = self.players[seat]
        s = self.stats[pid]
        to_call = self.cur_bet - self.bets[seat]

        if self.street == "preflop":
            if pid not in self.pre_seen:
                self.pre_seen.add(pid)
                s.pre_hands += 1
            if self.raises == 0:
                if not (seat == self.bb_seat and to_call == 0 and kind == "check"):
                    s.open_opp += 1
                    if kind == "raise":
                        s.open_raise += 1
            else:
                s.vs_opp += 1
                if pid in self.raisers and to_call > 0:  # an opener facing a re-raise
                    s.r3_opp += 1
                    if kind == "fold":
                        s.r3_fold += 1
                if kind == "fold":
                    s.vs_fold += 1
                elif kind == "call":
                    s.vs_call += 1
                elif kind == "raise":
                    s.vs_raise += 1
            if kind in ("call", "raise") and pid not in self.vpip_done:
                self.vpip_done.add(pid)
                s.vpip += 1
            if kind == "raise":
                self.raisers.add(pid)
            if kind == "raise" and pid not in self.pfr_done:
                self.pfr_done.add(pid)
                s.pfr += 1
            if kind == "raise" and amount >= 100:
                s.shove_pre += 1
        else:
            if to_call > 0:
                s.vsbet_opp += 1
                if kind == "fold":
                    s.vsbet_fold += 1
                elif kind == "call":
                    s.vsbet_call += 1
                elif kind == "raise":
                    s.vsbet_raise += 1
            else:
                s.bet_opp += 1
                if kind == "raise":
                    s.bet += 1
                    pot_before = max(1, ev.get("pot", 0) - amount)
                    s.bet_ratio_sum += min(3.0, amount / pot_before)

        # advance the public state
        if kind == "fold":
            self.alive[seat] = False
        elif kind == "call":
            self.bets[seat] += amount
        elif kind == "raise":
            self.bets[seat] = amount
            if amount > self.cur_bet:
                self.cur_bet = amount
            if self.street == "preflop":
                self.raises += 1

    def record_showdown(self, revealed):
        for seat_str in revealed:
            seat = int(seat_str)
            if seat < len(self.players):
                self.stats[self.players[seat]].showdowns += 1

    # -- table-level views --
    def table_fold_to_raise(self, my_id):
        rates = [st.fold_to_raise_pre() for pid, st in self.stats.items() if pid != my_id]
        return sum(rates) / len(rates) if rates else 0.5
