"""The decision-maker: wires the tracker, ranges and simulation together.

`Brain` is independent of the SDK so it can be unit-tested directly; main.py
only translates between SDK objects and the plain tuples used here:
    ("fold",)  ("check",)  ("call",)  ("raise", raise_to_total)
"""

import sys
import time

import numpy as np

from .params import P
from .postflop import decide_by_ev
from .preflop import preflop_action
from .tracker import HandTracker
from .view import View



class Brain:
    def __init__(self, seed=None, aggression=None):
        self.tracker = HandTracker()
        self.rng = np.random.default_rng(seed)
        self.aggression = P["aggression"] if aggression is None else aggression
        self.my_id = None
        self.cost_row_ms = 0.006  # running estimate: ms per simulated row
        self.spent_ms = 0.0  # total thinking time this game (diagnostics)
        self.slowest_ms = 0.0

    # ---- observer hooks -------------------------------------------------
    # Hooks are wrapped so a bookkeeping bug can never crash the whole game.
    def on_match_start(self, info):
        self._safely(self._match_start, info)

    def on_hand_start(self, info):
        self._safely(self.tracker.start_hand, info)

    def on_action(self, ev):
        self._safely(self.tracker.record_action, ev)

    def on_street(self, ev):
        self._safely(lambda e: self.tracker.new_street(e["street"]), ev)

    def on_hand_end(self, info):
        self._safely(lambda i: self.tracker.record_showdown(i.get("revealed", {})), info)

    def on_match_end(self, info):
        if P["debug"] >= 0.5:
            print(f"[timing] thinking {self.spent_ms:.0f} ms total, slowest decision "
                  f"{self.slowest_ms:.0f} ms, {self.cost_row_ms * 1000:.1f} us/row", file=sys.stderr)

    def _match_start(self, info):
        self.my_id = info.get("player")
        self.tracker.start_match(info)

    @staticmethod
    def _safely(fn, arg):
        try:
            fn(arg)
        except Exception as exc:
            print(f"hook error: {exc!r}", file=sys.stderr)

    # ---- decisions ------------------------------------------------------
    def act(self, m):
        """Pick an action for the raw `act` message dict `m`."""
        start = time.perf_counter()
        rows = 0
        try:
            v = View(m)
            rows = self._rows_for(v)
            if v.clock_ms < 400:
                action = self._instant(v.to_call, v.pot)
            elif v.street == "preflop":
                action = preflop_action(v, self.tracker, self.rng, rows, self.aggression)
            else:
                action, equity, ev = decide_by_ev(
                    v, self.tracker, self.rng, v.opponents, rows, self.aggression
                )
                if P["debug"] >= 0.5:
                    self._log_decision(v, action, equity, ev)
            action = self._legalise(v, action)
        except Exception as exc:  # never let a bug cost us the whole game
            if P["debug"] >= 0.5:
                import traceback
                traceback.print_exc()
            print(f"brain error: {exc!r}", file=sys.stderr)
            action = self._instant(m.get("to_call", 0), m.get("pot", 0))
        elapsed_ms = (time.perf_counter() - start) * 1000
        self.spent_ms += elapsed_ms
        self.slowest_ms = max(self.slowest_ms, elapsed_ms)
        if rows > 0 and elapsed_ms > 1:
            self.cost_row_ms = 0.8 * self.cost_row_ms + 0.2 * (elapsed_ms / rows)
        return action

    # ---- internals ------------------------------------------------------
    def _rows_for(self, v):
        """How many simulation rows we can afford right now."""
        hands_left = max(1, self.tracker.num_hands - v.hand)
        per_hand_ms = v.clock_ms / hands_left + 100.0  # level spending per hand
        budget_ms = max(4.0, min(220.0, 0.16 * per_hand_ms))
        rows = int(budget_ms / max(self.cost_row_ms, 1e-4))
        if v.clock_ms < 3000:
            rows = min(rows, 500)
        return int(max(300, min(rows, 4000)))

    @staticmethod
    def _instant(to_call, pot):
        """Zero-thinking fallback: check when free, call only tiny bets."""
        if to_call == 0:
            return ("check",)
        if to_call / (pot + to_call) < 0.18:
            return ("call",)
        return ("fold",)

    @staticmethod
    def _legalise(v, action):
        """Make sure the chosen action is one the engine will take at face value."""
        kind = action[0]
        if kind == "check" and v.to_call > 0:  # checking into a bet would fold
            return ("call",) if v.to_call / (v.pot + v.to_call) < 0.18 else ("fold",)
        if kind == "raise" and not v.can_raise:
            return ("call",) if v.to_call > 0 else ("check",)
        if kind == "raise":
            target = int(max(v.min_raise_to, min(v.max_raise_to, action[1])))
            return ("raise", target)
        return action

    @staticmethod
    def _log_decision(v, action, equity, ev):
        from .cards import card_name
        hole = " ".join(card_name(c) for c in v.hole)
        board = " ".join(card_name(c) for c in v.board)
        options = {k if isinstance(k, str) else k[1]: round(x, 1) for k, x in ev.items()}
        print(f"[h{v.hand} {v.street}] {hole} | {board} pot={v.pot} call={v.to_call} "
              f"opps={len(v.opponents)} eq={equity:.2f} -> {action} ev={options}", file=sys.stderr)
