"""Monte Carlo core: opponent range pools and showdown simulation.

An opponent's possible holdings are modelled as a *pool* of two-card combos
with a strength percentile `q` (1 = strongest on the current board, 0 =
weakest). Pools are built by narrowing the opponent's preflop range with what
they did this hand, then keeping the strongest fraction. `simulate` then deals
every opponent a hand from its pool, completes the board and scores everyone,
returning the raw per-sample results that the strategy turns into equities and
expected values.
"""

import numpy as np

from .cards import COMBO_A, COMBO_B, COMBO_MASK, N_COMBOS, cards_mask
from .evalnp import evaluate
from .ranges import COMBO_PCT


class Pool:
    """A weighted-by-repetition set of possible holdings for one opponent."""

    __slots__ = ("combos", "q", "pct")

    def __init__(self, combos, q, pct):
        self.combos = combos  # int array of combo ids
        self.q = q  # strength percentile within this pool, 1 = strongest
        self.pct = pct  # absolute strength: percentile of the made hand among ALL hands on this board


class Sim:
    """Raw results of one simulation: scores for hero and each opponent."""

    __slots__ = ("hero", "opp", "q", "pct", "n", "k")

    def __init__(self, hero, opp, q, pct):
        self.hero = hero  # (n,) hero hand score
        self.opp = opp  # (n, k) opponent hand scores
        self.q = q  # (n, k) opponent strength percentile within his pool
        self.pct = pct  # (n, k) opponent absolute made-hand percentile on the current board
        self.n, self.k = opp.shape


def _equity_proxy(rng, combos, board, runouts):
    """Rough equity of each combo vs one random hand, over random runouts.

    Used to rank opponent holdings on a flop or turn so draws count as
    strong, not just made hands.
    """
    m = len(combos)
    need = 5 - len(board)
    rows = m * runouts
    hole = np.repeat(np.stack([COMBO_A[combos], COMBO_B[combos]], axis=1), runouts, axis=0)
    keys = rng.random((rows, 52))
    keys[:, board] = 2.0
    keys[np.arange(rows)[:, None], hole] = 2.0
    deal = np.argsort(keys, axis=1)[:, : 2 + need]
    full = np.concatenate([np.tile(board, (rows, 1)), deal[:, 2:]], axis=1)
    mine = evaluate(np.concatenate([hole, full], axis=1))
    theirs = evaluate(np.concatenate([deal[:, :2], full], axis=1))
    win = (mine > theirs) + 0.5 * (mine == theirs)
    return win.reshape(m, runouts).mean(axis=1)


def _absolute_percentile(free, cand, board):
    """Made-hand percentile of each candidate among every live combo on this board (0..1)."""
    live = np.flatnonzero(free)
    b = np.tile(np.asarray(board), (len(live), 1))
    everyone = np.sort(evaluate(np.concatenate([np.stack([COMBO_A[live], COMBO_B[live]], axis=1), b], axis=1)))
    mine = evaluate(np.concatenate([np.stack([COMBO_A[cand], COMBO_B[cand]], axis=1),
                                    np.tile(np.asarray(board), (len(cand), 1))], axis=1))
    below = np.searchsorted(everyone, mine, side="left")
    upto = np.searchsorted(everyone, mine, side="right")
    return (below + upto) / 2.0 / len(everyone)


def build_pool(rng, dead, board, lo, hi, keep, sample=260, runouts=8, skip=0.0):
    """Pool for one opponent.

    dead:  cards we know about (our hole cards and the board)
    board: community cards so far
    lo,hi: preflop percentile band the opponent's range lives in (0 = best)
    keep:  fraction (0..1] of that band, strongest on this board, to retain
    """
    dead_mask = cards_mask(dead)
    free = (COMBO_MASK & dead_mask) == 0
    cand = np.flatnonzero(free & (COMBO_PCT >= lo) & (COMBO_PCT <= hi))
    if len(cand) < 6:
        cand = np.flatnonzero(free)
    if len(cand) > sample:
        cand = rng.choice(cand, sample, replace=False)

    nb = len(board)
    abs_pct = 1.0 - COMBO_PCT[cand] if nb == 0 else _absolute_percentile(free, cand, board)
    if nb == 0:
        strength = -COMBO_PCT[cand]
    elif nb == 5:
        full = np.concatenate(
            [np.stack([COMBO_A[cand], COMBO_B[cand]], axis=1), np.tile(board, (len(cand), 1))],
            axis=1,
        )
        strength = evaluate(full).astype(np.float64)
    else:
        strength = _equity_proxy(rng, cand, np.asarray(board), runouts)
    strength = strength + rng.random(len(cand)) * (0.5 if nb == 5 else 1e-4)

    n_skip = int(skip * len(cand))
    n_keep = int(min(len(cand) - n_skip, max(6, round(keep * len(cand)))))
    if n_keep < 6:  # too little left after capping; ignore the cap
        n_skip, n_keep = 0, int(min(len(cand), max(6, round(keep * len(cand)))))
    order = np.argsort(-strength)[n_skip:n_skip + n_keep]  # strongest first, after the cap
    combos = cand[order]
    q = 1.0 - (np.arange(n_keep) + 0.5) / n_keep  # strongest -> near 1
    return Pool(combos, q, abs_pct[order])


def simulate(rng, hero, board, pools, n_rows):
    """Deal opponents from their pools, finish the board, score everyone."""
    k = len(pools)
    known = list(hero) + list(board)
    known_mask = cards_mask(known)
    need = 5 - len(board)

    over = int(n_rows * 1.4) + 32
    picks = [rng.integers(0, len(p.combos), over) for p in pools]
    combos = [p.combos[ix] for p, ix in zip(pools, picks)]
    qs = [p.q[ix] for p, ix in zip(pools, picks)]
    pcts = [p.pct[ix] for p, ix in zip(pools, picks)]

    masks = [COMBO_MASK[c] for c in combos]
    valid = np.ones(over, dtype=bool)
    for i in range(k):
        valid &= (masks[i] & known_mask) == 0
        for j in range(i + 1, k):
            valid &= (masks[i] & masks[j]) == 0
    sel = np.flatnonzero(valid)[:n_rows]
    n = len(sel)
    if n == 0:  # pathological (tiny pools colliding): fall back to a single row
        sel = np.array([0])
        n = 1

    opp_a = np.stack([COMBO_A[c[sel]] for c in combos], axis=1)  # (n, k)
    opp_b = np.stack([COMBO_B[c[sel]] for c in combos], axis=1)
    q = np.stack([x[sel] for x in qs], axis=1)
    pct = np.stack([x[sel] for x in pcts], axis=1)

    if need > 0:
        keys = rng.random((n, 52))
        keys[:, known] = 2.0
        rows = np.arange(n)[:, None]
        keys[rows, opp_a] = 2.0
        keys[rows, opp_b] = 2.0
        run = np.argsort(keys, axis=1)[:, :need]
        full_board = np.concatenate([np.tile(np.asarray(board, dtype=np.int64), (n, 1)), run], axis=1)
    else:
        full_board = np.tile(np.asarray(board, dtype=np.int64), (n, 1))

    hero_hands = np.concatenate([np.tile(np.asarray(hero), (n, 1)), full_board], axis=1)
    opp_hands = np.concatenate(
        [
            np.stack([opp_a.T.reshape(-1), opp_b.T.reshape(-1)], axis=1),
            np.tile(full_board, (k, 1)),
        ],
        axis=1,
    )
    scores = evaluate(np.concatenate([hero_hands, opp_hands], axis=0))
    hero_score = scores[:n]
    opp_score = scores[n:].reshape(k, n).T  # (n, k)
    return Sim(hero_score, opp_score, q, pct)


def showdown_share(hero, opp, alive):
    """Hero's share of the pot against the opponents marked in `alive`.

    hero: (n,) scores; opp: (n, k) scores; alive: (n, k) bool of who is still in.
    Returns an (n,) array: 1 for a win, 1/(1+ties) for a chop, 0 for a loss.
    """
    best = np.where(alive, opp, -1).max(axis=1)
    ties = ((opp == best[:, None]) & alive).sum(axis=1)
    return np.where(hero > best, 1.0, np.where(hero == best, 1.0 / (1 + ties), 0.0))
