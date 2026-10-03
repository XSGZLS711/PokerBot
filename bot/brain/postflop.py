"""Postflop (and big preflop spots): simulate, compare EVs, pick an action."""

import numpy as np

from .decide import evaluate_options, pick
from .engine import build_pool, simulate
from .oppranges import bet_sizes, postflop_keep, preflop_actions, preflop_band
from .params import P


def opponent_pools(v, tracker, rng, seats, sample=None, runouts=None):
    """One range pool per opponent seat, narrowed by their actions this hand."""
    sample = int(P["pool_sample"] if sample is None else sample)
    runouts = int(P["runouts"] if runouts is None else runouts)
    acts = preflop_actions(v.history)
    sizes = bet_sizes(v, tracker.sb, tracker.bb)
    dead = v.hole + v.board
    pools = []
    for seat in seats:
        stats = tracker.stats[v.players[seat]]
        lo, hi = preflop_band(v, seat, stats, acts)
        keep, skip = postflop_keep(v, seat, stats, sizes) if v.board else (1.0, 0.0)
        # the player who made the bet we face has shown strength: tighten by size
        if v.to_call > 0 and v.board and _last_aggressor(v) == seat:
            ratio = v.to_call / max(1, v.pot - v.to_call)
            if ratio > 0.9:
                keep *= 0.75
            if ratio > 1.8:
                keep *= 0.7
        pools.append(build_pool(rng, dead, v.board, lo, hi, max(keep, 0.04), sample, runouts, skip))
    return pools


def _last_aggressor(v):
    last = None
    for street, seat, kind, _ in v.history:
        if street == v.street and kind == "raise":
            last = seat
    return last


def fold_bases(v, tracker, seats):
    """Each opponent's base probability of folding to a bet or raise."""
    raised_now = {seat for street, seat, kind, _ in v.history if street == v.street and kind == "raise"}
    out = []
    for s in seats:
        st = tracker.stats[v.players[s]]
        if v.board:
            base = st.fold_to_bet()
            if s in raised_now:  # he already put money in this street; he is committed
                base *= P["agg_fold"]
        else:
            base = 0.9 * st.fold_to_raise_pre()
        out.append(base)
    return out


def decide_by_ev(v, tracker, rng, seats, n_rows, aggression=1.0, sample=None, runouts=None):
    """Full simulation-based decision. Returns (action, equity, ev)."""
    pools = opponent_pools(v, tracker, rng, seats, sample, runouts)
    sim = simulate(rng, v.hole, v.board, pools, n_rows)
    in_pos = all(v.in_position(s) for s in seats)
    raise_back = [tracker.stats[v.players[s]].raise_vs_bet() for s in seats]
    ev, equity = evaluate_options(v, sim, seats, fold_bases(v, tracker, seats), in_pos, raise_back)
    margin = (P["margin_rel"] * v.pot + P["margin_abs"]) / max(aggression, 0.2)
    if v.to_call > 0:  # raising over a bet bloats the pot and invites a stronger re-raise
        margin += P["raise_bet_pen"] * v.pot
    if equity < 0.30:  # pure bluffs need a clearer edge, since fold rates are only estimates
        margin *= P["bluff_mult"]
    return pick(v, ev, margin), equity, ev
