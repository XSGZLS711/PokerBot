"""A parsed, strategy-friendly snapshot of the decision point."""

from .cards import parse_all


class View:
    """Everything the strategy needs at one `act`, with cards as ints."""

    def __init__(self, m):
        self.hand = m["hand"]
        self.seat = m["seat"]
        self.players = m["players"]
        self.street = m["street"]
        self.board = parse_all(m["board"])
        self.hole = parse_all(m["hole"])
        self.pot = m["pot"]
        self.to_call = m["to_call"]
        self.min_raise_to = m["min_raise_to"]
        self.max_raise_to = m["max_raise_to"]
        self.can_raise = m["can_raise"]
        self.stacks = m["stacks"]
        self.street_bets = m["street_bets"]
        self.folded = m["folded"]
        self.button = m["button"]
        self.history = m["history"]
        # The engine always sends the clock; if it were ever missing, assume a full
        # bank rather than silently falling back to the zero-thinking strategy.
        self.clock_ms = m.get("clock_ms", 30000)
        self.n = len(self.stacks)

    @property
    def my_stack(self):
        return self.stacks[self.seat]

    @property
    def my_bet(self):
        return self.street_bets[self.seat]

    @property
    def current_bet(self):
        """Highest bet on the table this street."""
        return max(self.street_bets)

    @property
    def opponents(self):
        """Seats still in the hand other than us."""
        return [s for s in range(self.n) if s != self.seat and not self.folded[s]]

    @property
    def live_count(self):
        return sum(1 for f in self.folded if not f)

    def post_order(self, seat):
        """Postflop acting order: 0 = first to act (small blind) ... n-1 = button."""
        return (seat - 1) % self.n

    def pre_order(self, seat):
        """Preflop acting order: 0 = first to act (under the gun) ... n-1 = big blind."""
        if self.n == 2:
            return 0 if seat == 0 else 1  # heads-up: button (seat 0) acts first
        return (seat - 3) % self.n

    def in_position(self, other):
        """Do we act after `other` on every postflop street?"""
        return self.post_order(self.seat) > self.post_order(other)

    def behind_count(self):
        """Live players who still act after us preflop (blinds included)."""
        mine = self.pre_order(self.seat)
        return sum(
            1 for s in range(self.n)
            if s != self.seat and not self.folded[s] and self.pre_order(s) > mine
        )

    def effective_stack(self):
        """Chips we can still put in: our stack capped by the deepest live opponent."""
        deepest = max((self.stacks[s] for s in self.opponents), default=0)
        return min(self.my_stack, deepest)
