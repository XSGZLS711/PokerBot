"""Preflop strategy.

Unopened pots and ordinary single raises are played from percentile ranges
(fast, and robust). Big or re-raised pots go to the simulation-based EV
engine, which compares calling, folding and re-raising against ranges built
from what each opponent has actually been doing.
"""

import numpy as np

from .decide import realization
from .engine import simulate, showdown_share
from .oppranges import preflop_actions, preflop_band
from .params import P
from .postflop import opponent_pools
from .ranges import hand_pct, playability

# Open-raise range (fraction of all hands) by how many live players act after us.
OPEN_BY_BEHIND = {1: 0.42, 2: 0.36, 3: 0.27, 4: 0.21, 5: 0.17, 6: 0.15, 7: 0.14, 8: 0.13}


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def _legal_raise(v, target):
    """Clamp a raise-to total into the legal range (jam when it is close)."""
    target = int(round(target))
    if target >= 0.55 * (v.my_stack + v.my_bet):
        return ("raise", v.max_raise_to)
    return ("raise", int(_clamp(target, v.min_raise_to, v.max_raise_to)))


def preflop_action(v, tracker, rng, n_rows, aggression=1.0):
    pct = hand_pct(v.hole[0], v.hole[1])
    acts = preflop_actions(v.history)
    raises = sum(1 for a in v.history if a[0] == "preflop" and a[2] == "raise")
    if raises == 0:
        return _unopened(v, tracker, pct, aggression)
    return _facing_raise(v, tracker, rng, n_rows, pct, acts, raises, aggression)


def _unopened(v, tracker, pct, aggression):
    bb = tracker.bb
    limpers = sum(1 for a in v.history if a[0] == "preflop" and a[2] == "call")

    if v.to_call == 0:  # big blind with the option
        if limpers and pct <= 0.14 * aggression and v.can_raise:
            return _legal_raise(v, bb * (3 + limpers))
        return ("check",)

    behind = v.behind_count()
    base = OPEN_BY_BEHIND.get(behind, 0.13)
    table_fold = tracker.table_fold_to_raise(v.players[v.seat])
    adapt = _clamp(1.0 + (table_fold - 0.5), 0.85, 1.35)
    threshold = base * adapt * aggression * P["open_scale"] * (0.85 if limpers else 1.0)

    if pct <= threshold and v.can_raise:
        size = bb * 3 if behind == 1 else bb * 2.5
        return _legal_raise(v, size + limpers * bb)
    if behind == 1 and limpers == 0 and pct <= 0.58:
        return ("call",)  # small blind completes cheaply
    return ("fold",)


def _three_bet_bluff_pays(v, opener_stats, raise_to, mult):
    """Is re-raising a playable hand profitable given how often the opener folds to 3-bets?

    If he folds we win the pot. If he continues we assume only ~22% equity (he has a
    real hand, and sometimes 4-bets and we give up), which prices the downside.
    """
    fold = opener_stats.fold_to_3bet() * (0.92 ** v.behind_count())
    if opener_stats.fold_to_3bet() < 0.6:
        return False
    target = min(v.max_raise_to, raise_to * mult)
    added = target - v.my_bet
    ev = fold * v.pot + (1 - fold) * (0.22 * (v.pot + 2 * (target - raise_to)) - added)
    return ev > 1.0


def _call_is_profitable(v, tracker, rng, n_rows, acts, in_pos):
    """Price a call against the ranges of everyone already in, using pot odds
    and how well this particular hand realises its equity."""
    seats = [s for s in v.opponents if acts.get(s)] or v.opponents
    pools = opponent_pools(v, tracker, rng, seats)
    sim = simulate(rng, v.hole, v.board, pools, n_rows)
    equity = float(showdown_share(sim.hero, sim.opp, np.ones(sim.opp.shape, dtype=bool)).mean())
    equity *= (1.0 - P["pre_squeeze"]) ** v.behind_count()
    position = 1.0 if in_pos else 0.93
    real = position * (0.85 + 0.25 * playability(v.hole[0], v.hole[1])) * P["pre_real"]
    call = min(v.to_call, v.my_stack)
    return real * equity * (v.pot + call) - call > 0


def _facing_raise(v, tracker, rng, n_rows, pct, acts, raises, aggression):
    bb = tracker.bb
    last_raiser = None
    callers_since = 0
    for street, seat, kind, _ in v.history:
        if street != "preflop":
            continue
        if kind == "raise":
            last_raiser, callers_since = seat, 0
        elif kind == "call":
            callers_since += 1

    stats = tracker.stats[v.players[last_raiser]]
    _, range_hi = preflop_band(v, last_raiser, stats, acts, widen=False)
    stack_total = v.my_stack + v.my_bet
    big = v.to_call >= 0.2 * stack_total

    if raises == 1 and not big:
        in_pos = v.in_position(last_raiser)
        raise_to = v.current_bet
        t3 = _clamp(P["t3_k"] * range_hi, 0.02, 0.10)
        if callers_since:
            t3 *= 1.2
        tc = _clamp((P["call_k_ip"] if in_pos else P["call_k_oop"]) * range_hi, 0.03, 0.32)
        if v.seat == tracker.bb_seat:
            tc *= 1.3
        size_bb = raise_to / bb
        if size_bb > 3.0:
            tc *= 3.0 / size_bb
        t3, tc = t3 * aggression, tc * aggression
        mult = 3.0 if in_pos else 3.6
        if pct <= t3 and v.can_raise:
            return _legal_raise(v, raise_to * mult + callers_since * raise_to)
        if (P["bluff3"] >= 0.5 and v.can_raise and not callers_since and pct <= 0.32
                and playability(v.hole[0], v.hole[1]) >= 0.55
                and rng.random() < P["bluff3_freq"]
                and _three_bet_bluff_pays(v, stats, raise_to, mult)):
            return _legal_raise(v, raise_to * mult)
        if P["pre_ev_call"] >= 0.5:
            if _call_is_profitable(v, tracker, rng, n_rows, acts, in_pos):
                return ("call",)
            return ("fold",)
        if pct <= tc:
            return ("call",)
        return ("fold",)

    # Re-raised or large pot. Re-raising again is for premium hands only (a 3-bettor or
    # 4-bettor rarely folds, so there is little fold equity to bluff with); everything
    # else is a call-or-fold decision priced by simulating against the ranges in play.
    t4 = _clamp(P["t4_k"] * range_hi, 0.007, 0.035) * aggression
    if pct <= t4 and v.can_raise:
        return ("raise", v.max_raise_to if raises >= 3 else _legal_raise(v, 2.4 * v.current_bet)[1])
    seats = [s for s in v.opponents if acts.get(s)]
    if not seats:
        seats = v.opponents
    pools = opponent_pools(v, tracker, rng, seats)
    sim = simulate(rng, v.hole, v.board, pools, n_rows)
    call = min(v.to_call, v.my_stack)
    equity = float(showdown_share(sim.hero, sim.opp, np.ones(sim.opp.shape, dtype=bool)).mean())
    in_pos = all(v.in_position(s) for s in seats)
    ev_call = realization(v, in_pos, sim.k) * equity * (v.pot + call) - call
    return ("call",) if ev_call > 0 else ("fold",)
