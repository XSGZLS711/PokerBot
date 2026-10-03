"""How real opponents respond to a bet, learned from recorded ladder games.

For ~4,400 decisions by the tournament field (tools/ analysis of data/replays) we tabulated the
chance a player folds, and the chance he raises, when facing a bet - by the size of the bet
relative to the pot and by how strong his hand is (percentile of his made hand among all
possible hands on that board; draws count as weak, which is how the table was measured).

The pattern is steep: against a pot-sized or larger bet even top pair folds about half the time
and a middle pair three quarters of the time, so the players who call a big raise are mostly
holding the top ~15% of hands. A raise or shove with one pair therefore runs into a far
stronger range than "the top half of his range", which an earlier version assumed.
"""

import numpy as np

# bet size as a fraction of the pot the bet is facing (bucket centres, geometric)
_SIZES = np.array([0.2, 0.5, 0.95, 2.0])
# hand strength percentile (bucket centres)
_STRENGTH = np.array([0.15, 0.425, 0.65, 0.825, 0.95])

# rows: bet size bucket; columns: hand strength bucket (weakest -> strongest)
_FOLD = np.array([
    [0.60, 0.45, 0.32, 0.08, 0.03],   # <= 0.35 pot
    [0.84, 0.68, 0.54, 0.22, 0.05],   # 0.35 - 0.7
    [0.94, 0.87, 0.69, 0.44, 0.06],   # 0.7 - 1.2
    [0.97, 0.92, 0.76, 0.51, 0.11],   # > 1.2 (shove-like)
])
_RAISE = np.array([
    [0.03, 0.05, 0.05, 0.09, 0.50],
    [0.00, 0.02, 0.00, 0.08, 0.40],
    [0.01, 0.01, 0.03, 0.04, 0.30],
    [0.00, 0.00, 0.02, 0.06, 0.35],
])

FIELD_FOLD_TO_BET = 0.47  # average fold-to-bet rate this table was measured at


def _lookup(table, size_ratio, strength):
    """Interpolate `table` at one bet size (scalar) for an array of hand strengths."""
    x = np.log(np.clip(size_ratio, 0.05, 6.0))
    xs = np.log(_SIZES)
    if x <= xs[0]:
        lo = hi = 0
        w = 0.0
    elif x >= xs[-1]:
        lo = hi = len(xs) - 1
        w = 0.0
    else:
        hi = int(np.searchsorted(xs, x))
        lo = hi - 1
        w = (x - xs[lo]) / (xs[hi] - xs[lo])
    row_lo = np.interp(strength, _STRENGTH, table[lo])
    if hi == lo:
        return row_lo
    return (1 - w) * row_lo + w * np.interp(strength, _STRENGTH, table[hi])


def fold_probability(size_ratio, strength, fold_tendency=FIELD_FOLD_TO_BET):
    """Chance of folding to a bet of `size_ratio` x pot, per hand strength in [0, 1].

    fold_tendency is this particular opponent's smoothed fold-to-bet rate; it scales the
    odds relative to the field average (equal to the field average -> no change).
    """
    p = _lookup(_FOLD, size_ratio, strength)
    t = np.clip(fold_tendency, 0.05, 0.95)
    mult = (t / (1 - t)) / (FIELD_FOLD_TO_BET / (1 - FIELD_FOLD_TO_BET))
    return np.clip(p * mult / (1 - p + p * mult), 0.0, 0.99)


def raise_probability(size_ratio, strength):
    """Chance of re-raising instead of calling, per hand strength."""
    return _lookup(_RAISE, size_ratio, strength)
