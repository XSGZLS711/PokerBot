"""Preflop hand strength and percentile ranges.

COMBO_PCT[c] is the preflop percentile of combo c: 0.0 is the very best hand,
1.0 the very worst. "Top 20%" therefore means COMBO_PCT < 0.20. Hands in the
same class share a percentile, placed at the middle of the class's slice of
the 1326 combos. Ordering uses equity against three random hands, which is a
fair stand-in for the multiway pots a 4-6 handed table produces.
"""

import numpy as np

from .cards import COMBO_A, COMBO_B, COMBO_CLASS, N_COMBOS, class_key
from .preflop_data import EQUITY

# Class strength used for ordering (equity vs 3 random hands).
_CLASS_EQ = np.array(EQUITY[3])

_class_size = np.bincount(COMBO_CLASS, minlength=169)
_order = np.argsort(-_CLASS_EQ, kind="stable")  # best class first
_cum_before = np.zeros(169)
_cum_before[_order] = np.cumsum(_class_size[_order]) - _class_size[_order]
_CLASS_PCT = (_cum_before + _class_size / 2.0) / N_COMBOS

COMBO_PCT = _CLASS_PCT[COMBO_CLASS]  # (1326,) float


def hand_pct(card_a, card_b):
    """Preflop percentile (0 = best) of a two-card holding."""
    return float(_CLASS_PCT[class_key(card_a, card_b)])


def equity_vs_random(card_a, card_b, opponents):
    """Table equity of a holding against `opponents` (1..5) random hands."""
    k = min(max(opponents, 1), 5)
    return EQUITY[k][class_key(card_a, card_b)]


def playability(card_a, card_b):
    """Rough 0..1 score of how easily a starting hand turns into strong hands or draws.

    Pairs, suited and connected hands realise more of their raw equity than
    offsuit, disconnected ones, so calls should be priced with this in mind.
    """
    ra, rb = card_a % 13, card_b % 13
    hi, lo = max(ra, rb), min(ra, rb)
    suited = card_a // 13 == card_b // 13
    gap = hi - lo
    score = 0.25
    if hi == lo:
        score += 0.35
    if suited:
        score += 0.25
    if hi != lo and gap <= 1:
        score += 0.15
    elif hi != lo and gap == 2:
        score += 0.08
    if hi >= 9:  # ten or better
        score += 0.10
    return min(score, 1.0)
