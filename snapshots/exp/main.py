"""MAC Poker Bot Tournament entry.

All the thinking lives in the `brain` package next to this file; this module
only adapts the macpoker SDK to it.

Strategy in one paragraph: preflop we play position-based ranges, adapting
how wide we open to how often the table folds; postflop (and in big preflop
pots) we Monte Carlo our equity against a range built for each opponent from
what they did this hand and their running stats, then pick the action with the
best expected value, including the chance that opponents fold to a bet.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from macpoker import Bot  # noqa: E402

from brain.policy import Brain  # noqa: E402


class TournamentBot(Bot):
    name = "brain"

    def __init__(self):
        self.brain = Brain()

    def on_match_start(self, info):
        self.brain.on_match_start(info)

    def on_hand_start(self, info):
        self.brain.on_hand_start(info)

    def on_action(self, event):
        self.brain.on_action(event)

    def on_street(self, event):
        self.brain.on_street(event)

    def on_hand_end(self, info):
        self.brain.on_hand_end(info)

    def on_match_end(self, info):
        self.brain.on_match_end(info)

    def act(self, state):
        action = self.brain.act(state.raw())
        kind = action[0]
        if kind == "raise":
            if action[1] >= state.max_raise_to:
                return state.all_in()
            return state.raise_to(action[1])
        if kind == "call":
            return state.call()
        if kind == "check":
            return state.check()
        return state.fold()
