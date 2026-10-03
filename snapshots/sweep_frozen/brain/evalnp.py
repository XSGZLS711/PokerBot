"""Vectorised hold'em hand evaluator (numpy).

Cards are ints 0..51 with rank = c % 13 (0 = deuce ... 12 = ace) and
suit = c // 13, the same layout the macpoker engine uses.

`evaluate(cards)` takes an (N, n) integer array with n in {5, 6, 7} and
returns an (N,) int32 array of hand scores: a higher score is a better hand,
equal scores tie. Everything is computed from per-row rank / suit histograms
and 13-bit rank masks, so one call scores thousands of hands in a few
milliseconds.

Score layout (4 bits per field):  category << 20 | f1 << 16 | ... | f5
    category: 8 straight flush, 7 quads, 6 full house, 5 flush, 4 straight,
              3 trips, 2 two pair, 1 pair, 0 high card
    f1..f5:   tie-break ranks in order of importance
"""

import numpy as np

_R13 = np.arange(13)
_POW = (1 << np.arange(13)).astype(np.int32)

# _HB[m]    = index of the highest set bit of m (0 when m == 0)
# _STRIP[m] = m with its highest set bit cleared
_HB = np.zeros(1 << 13, dtype=np.int32)
_STRIP = np.zeros(1 << 13, dtype=np.int32)
for _m in range(1, 1 << 13):
    _hb = _m.bit_length() - 1
    _HB[_m] = _hb
    _STRIP[_m] = _m ^ (1 << _hb)
del _m, _hb


def _straight_top(mask):
    """Top rank of the best straight in a 13-bit rank mask, or -1.

    The mask is widened to 14 bits so the ace also plays low (A-2-3-4-5).
    """
    m14 = (mask << 1) | (mask >> 12)
    run = m14 & (m14 >> 1) & (m14 >> 2) & (m14 >> 3) & (m14 >> 4)
    return np.where(run != 0, _HB[run] + 3, -1)


def _top5(mask):
    """Five highest ranks present in a rank mask, as five arrays."""
    a = _HB[mask]
    mask = _STRIP[mask]
    b = _HB[mask]
    mask = _STRIP[mask]
    c = _HB[mask]
    mask = _STRIP[mask]
    d = _HB[mask]
    mask = _STRIP[mask]
    e = _HB[mask]
    return a, b, c, d, e


def _pack(cat, a=0, b=0, c=0, d=0, e=0):
    return (cat << 20) | (a << 16) | (b << 12) | (c << 8) | (d << 4) | e


def evaluate(cards):
    """Score every row of an (N, n) card array, n in {5, 6, 7}."""
    cards = np.asarray(cards)
    n_rows = cards.shape[0]
    ranks = cards % 13
    suits = cards // 13
    row = np.arange(n_rows)[:, None]

    rank_counts = np.bincount((row * 13 + ranks).ravel(), minlength=n_rows * 13)
    rank_counts = rank_counts.reshape(n_rows, 13)
    suit_counts = np.bincount((row * 4 + suits).ravel(), minlength=n_rows * 4)
    suit_counts = suit_counts.reshape(n_rows, 4)

    m1 = (rank_counts >= 1).astype(np.int32) @ _POW  # ranks held at least once
    m2 = (rank_counts >= 2).astype(np.int32) @ _POW  # ... at least twice
    m3 = (rank_counts >= 3).astype(np.int32) @ _POW
    m4 = (rank_counts >= 4).astype(np.int32) @ _POW

    # Flush: rank mask of the (at most one) suit with 5+ cards.
    flush_suit = suit_counts.argmax(axis=1)
    is_flush = suit_counts.max(axis=1) >= 5
    flush_mask = np.where(suits == flush_suit[:, None], _POW[ranks], 0).sum(axis=1)
    flush_mask = np.where(is_flush, flush_mask, 0).astype(np.int32)

    straight_flush = _straight_top(flush_mask)
    straight = _straight_top(m1)

    one = np.int32(1)

    # Quads: quad rank + best remaining card.
    quad = _HB[m4]
    quad_kicker = _HB[m1 ^ (one << quad)]
    # Full house / trips: highest trips rank, then highest other pair.
    trips = _HB[m3]
    pair_rest = m2 ^ (one << trips)  # only meaningful when m3 != 0
    # Two pair / pair: two highest pair ranks.
    pair_hi = _HB[m2]
    pair_rest2 = m2 ^ (one << pair_hi)
    pair_lo = _HB[pair_rest2]

    has_quads = m4 != 0
    has_trips = m3 != 0
    has_full = has_trips & (pair_rest != 0)
    has_two_pair = (m2 != 0) & (pair_rest2 != 0)
    has_pair = m2 != 0

    # Kickers for each pattern.
    tp_kicker = _HB[m1 & ~(one << pair_hi) & ~(one << pair_lo)]
    k_pair = _top5(m1 ^ (one << pair_hi))
    k_trips = _top5(m1 ^ (one << trips))
    high = _top5(m1)
    flush_top = _top5(flush_mask)

    score = _pack(0, *high)
    score = np.where(has_pair, _pack(1, pair_hi, k_pair[0], k_pair[1], k_pair[2]), score)
    score = np.where(has_two_pair, _pack(2, pair_hi, pair_lo, tp_kicker), score)
    score = np.where(has_trips, _pack(3, trips, k_trips[0], k_trips[1]), score)
    score = np.where(straight >= 0, _pack(4, straight), score)
    score = np.where(is_flush, _pack(5, *flush_top), score)
    score = np.where(has_full, _pack(6, trips, _HB[pair_rest]), score)
    score = np.where(has_quads, _pack(7, quad, quad_kicker), score)
    score = np.where(straight_flush >= 0, _pack(8, straight_flush), score)
    return score.astype(np.int32)
