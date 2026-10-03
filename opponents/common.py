"""Shared helpers for the local sparring partners (not part of the submission)."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "bot"))

import numpy as np  # noqa: E402
from brain.cards import parse_all  # noqa: E402
from brain.evalnp import evaluate  # noqa: E402
from brain.ranges import hand_pct  # noqa: E402

_rng = np.random.default_rng(12345)


def pct_of(hole):
    a, b = parse_all(hole)
    return hand_pct(a, b)


def category(hole, board):
    """Made-hand category 0..8 using hole + board (needs >=3 board cards)."""
    cards = np.array([parse_all(hole + board)])
    if cards.shape[1] < 5:
        return 0
    return int(evaluate(cards)[0] >> 20)


def top_pair_or_better(hole, board):
    """True if we have at least a pair using a hole card on the board."""
    if not board:
        return False
    cat = category(hole, board)
    board_cat = category(board[:5], []) if len(board) >= 5 else 0
    if cat >= 2 and cat > board_cat:
        return True
    ranks = "23456789TJQKA"
    top = max(ranks.index(c[0]) for c in board)
    return any(ranks.index(h[0]) >= top for h in hole) and any(
        h[0] == b[0] for h in hole for b in board)


def mc_equity(hole, board, opponents, n=300):
    """Equity vs `opponents` random hands (what a typical student bot computes)."""
    hole_i, board_i = parse_all(hole), parse_all(board)
    need = 5 - len(board_i)
    keys = _rng.random((n, 52))
    keys[:, hole_i + board_i] = 2.0
    deal = np.argsort(keys, axis=1)[:, : 2 * opponents + need]
    full = np.concatenate([np.tile(board_i, (n, 1)).astype(int), deal[:, 2 * opponents:]], axis=1)
    mine = evaluate(np.concatenate([np.tile(hole_i, (n, 1)), full], axis=1))
    best = np.full(n, -1)
    for i in range(opponents):
        s = evaluate(np.concatenate([deal[:, 2 * i: 2 * i + 2], full], axis=1))
        best = np.maximum(best, s)
    return float(((mine > best) + 0.5 * (mine == best)).mean())


def pot_odds(s):
    return s.to_call / (s.pot + s.to_call) if s.to_call else 0.0


def raise_or_call(s, target):
    if s.can_raise and target >= s.min_raise_to:
        return s.raise_to(min(target, s.max_raise_to))
    return s.call() if s.to_call else s.check()
