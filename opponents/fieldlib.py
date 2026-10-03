"""Shared feature definitions for the field-clone bots (see tools/fit_field.py)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))

import numpy as np  # noqa: E402

from brain.cards import COMBO_A, COMBO_B, COMBO_MASK, cards_mask, parse_all  # noqa: E402
from brain.evalnp import evaluate  # noqa: E402
from brain.ranges import hand_pct  # noqa: E402

PRE_EDGES = [0.03, 0.06, 0.10, 0.15, 0.20, 0.27, 0.35, 0.50, 0.70, 1.01]   # hand percentile buckets
POST_EDGES = [0.30, 0.50, 0.70, 0.85, 0.95, 1.01]                          # made-hand percentile buckets
RATIO_EDGES = [0.4, 0.8, 99]                                              # facing-bet size / pot buckets


def pre_bucket(hole):
    a, b = parse_all(hole)
    p = hand_pct(a, b)
    return next(i for i, e in enumerate(PRE_EDGES) if p < e)


def position_bucket(behind):
    return "late" if behind <= 2 else "mid" if behind <= 4 else "early"


def ratio_bucket(ratio):
    return 1 + next(i for i, e in enumerate(RATIO_EDGES) if ratio <= e)


def post_strength(hole, board):
    """Share of all other two-card hands this hand beats on the current board (0..1)."""
    h = parse_all(hole)
    b = parse_all(board)
    dead = cards_mask(h + b)
    free = np.flatnonzero((COMBO_MASK & dead) == 0)
    mine = evaluate(np.array([h + b]))[0]
    others = np.concatenate([np.stack([COMBO_A[free], COMBO_B[free]], axis=1), np.tile(b, (len(free), 1))], axis=1)
    theirs = evaluate(others)
    return float(((mine > theirs) + 0.5 * (mine == theirs)).mean())
