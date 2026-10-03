"""A behavioural clone of the real tournament field (fit by tools/fit_field.py).

Plays by empirical action frequencies measured from recorded games, per situation
(street, hand-strength bucket, position, what it faces) and per style (tight/std/loose).
Not loadable on its own: see field_tight.py / field_std.py / field_loose.py.
"""
import json
import os
import random

from macpoker import Bot
from fieldlib import post_strength, pre_bucket, position_bucket, ratio_bucket, POST_EDGES

_DATA = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "field_data.json")))
SMOOTH = 6.0  # how many pooled samples a style-specific (or bot-specific) cell is blended with


class FieldBot(Bot):
    def __init__(self, style="std"):
        self.style = style
        self.rng = random.Random()

    def _probs(self, key):
        mine = _DATA["cells"].get(self.style, {}).get(key, {})
        pooled = _DATA["cells"]["all"].get(key, {})
        n_all = sum(pooled.values())
        n_mine = sum(mine.values())
        acts = set(mine) | set(pooled)
        if not acts:
            return None
        return {a: (mine.get(a, 0) + SMOOTH * (pooled.get(a, 0) / n_all if n_all else 0)) / (n_mine + (SMOOTH if n_all else 0))
                for a in acts}

    def _ratio(self, key, default):
        for st in (self.style, "all"):
            lst = _DATA["sizes"].get(st, {}).get(key)
            if lst:
                return self.rng.choice(lst)
        return default

    def act(self, s):
        hole, board = s.hole, s.board
        if s.street == "preflop":
            level = sum(1 for h in s.history if h[0] == "preflop" and h[2] == "raise")
            behind = s.num_players - 1 - ((s.seat - 3) % s.num_players)
            key = f"pre|{pre_bucket(hole)}|{position_bucket(behind)}|{min(level, 2)}"
        else:
            strength = post_strength(hole, board)
            bucket = next(i for i, e in enumerate(POST_EDGES) if strength <= e)
            facing = ratio_bucket(s.to_call / max(s.pot - s.to_call, 1)) if s.to_call > 0 else 0
            key = f"post|{s.street}|{bucket}|{facing}"

        probs = self._probs(key)
        if probs is None:
            action = "check" if s.to_call == 0 else "fold"
        else:
            r, acc, action = self.rng.random() * sum(probs.values()), 0.0, "fold"
            for a, p in probs.items():
                acc += p
                if r <= acc:
                    action = a
                    break

        if action == "raise" and s.can_raise:
            if s.street == "preflop":
                target = int(round(self._ratio(key, 2.5) * max(max(s.street_bets), 2)))
            else:
                target = int(round(s.street_bets[s.seat] + self._ratio(key, 0.66) * s.pot))
            return s.raise_to(max(s.min_raise_to, min(target, s.max_raise_to)))
        if action in ("call", "raise"):
            return s.call() if s.to_call > 0 else s.check()
        if action == "check":
            return s.check() if s.to_call == 0 else s.fold()
        return s.fold() if s.to_call > 0 else s.check()
