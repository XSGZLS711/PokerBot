"""Expected-value comparison of the legal actions at one decision.

All values are chips gained relative to folding right now (fold = 0). They
come from one batch of simulated showdowns (`engine.Sim`):

  call   hero's share of the final pot, minus the chips put in
  check  hero's share of the current pot
  raise  opponents fold with a probability taken from their stats (the weakest
         hands fold first); if everyone folds we take the pot, otherwise we
         get our showdown share against only the opponents who stayed in

This is a one-street look-ahead: it does not model later betting, so a
`realization` factor trims our share a little when we are out of position or
the pot is multiway.
"""

import numpy as np

from .engine import showdown_share
from .params import P
from .response import fold_probability as learned_fold, raise_probability as learned_raise


def _clip(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


def realization(v, in_position, k):
    """How much of its raw equity a hand realises over the streets to come."""
    if v.street == "river":
        r = 1.0
    else:
        r = P["real_ip"] if in_position else P["real_oop"]
    return r * (0.985 ** max(0, k - 1))


def raise_targets(v):
    """Candidate raise-to totals (street totals), smallest first.

    Sizes stay in a believable range; a shove is only offered when the stack
    is short relative to the pot (or a raise would leave almost nothing behind).
    """
    if not v.can_raise:
        return []
    pot, call, base = v.pot, v.to_call, v.my_bet
    lo, hi = v.min_raise_to, v.max_raise_to
    if call == 0:
        raw = [round(f * pot) for f in (0.33, 0.55, 0.80)]
        if v.street == "river":
            raw.append(round(1.2 * pot))
    else:
        after_call = pot + call
        raw = [v.current_bet + round(f * after_call) for f in (0.6, 1.0)]
    if v.my_stack <= 1.6 * (pot + call):
        raw.append(hi)
    out = set()
    for t in raw:
        t = int(max(lo, min(hi, t)))
        added = t - base
        # a raise that leaves very little behind is just a shove
        if hi - t < 0.35 * (pot + added):
            t = hi
        out.add(t)
    return sorted(out)


def evaluate_options(v, sim, seats, tendencies, in_position, rng):
    """EV of each legal action.

    seats:       opponent seats, aligned with the columns of `sim`
    tendencies:  per-opponent smoothed fold-to-bet rate (scales the learned response table)
    Returns (ev, equity) where ev maps "fold" / "call" / "check" / ("raise", to)
    to chips relative to folding now.
    """
    pot = v.pot
    stack = v.my_stack
    call = min(v.to_call, stack)
    alive = np.ones(sim.opp.shape, dtype=bool)
    equity = float(showdown_share(sim.hero, sim.opp, alive).mean())
    r = realization(v, in_position, sim.k)

    ev = {}
    if v.to_call > 0:
        ev["fold"] = 0.0
        ev["call"] = r * equity * (pot + call) - call
    else:
        ev["check"] = r * equity * pot

    opp_stacks = np.array([v.stacks[s] for s in seats], dtype=np.float64)
    opp_bets = np.array([v.street_bets[s] for s in seats], dtype=np.float64)
    # one set of random numbers shared by every candidate size keeps the comparison fair
    u_fold = rng.random(sim.opp.shape)
    u_raise = rng.random(sim.opp.shape)
    for target in raise_targets(v):
        added = target - v.my_bet
        if added <= 0 or added > stack:
            continue
        owed = np.minimum(np.maximum(target - opp_bets, 0.0), opp_stacks)  # chips each opponent must add
        pot_after = pot + added
        values = []
        # Learned fold rates are an average over the field, so also value the raise assuming
        # opponents fold less often than that, and keep the worse of the two.
        for trust in (1.0, P["fold_trust"]):
            fold = np.zeros(sim.opp.shape)
            again = np.zeros(sim.opp.shape)
            for i in range(sim.k):
                if opp_stacks[i] <= 0:
                    continue  # an all-in player cannot fold
                ratio = owed[i] / max(pot_after - owed[i], 1.0)
                fold[:, i] = learned_fold(ratio, sim.pct[:, i], tendencies[i]) * trust
                again[:, i] = learned_raise(ratio, sim.pct[:, i])
            cont = u_fold >= fold
            n_cont = cont.sum(axis=1)
            final_pot = pot_after + (cont * owed[None, :]).sum(axis=1)
            share = showdown_share(sim.hero, sim.opp, cont)
            rows = np.where(n_cont == 0, float(pot), share * final_pot - added)
            # A continuing opponent may re-raise instead of calling. We stay in only if we
            # really are ahead; otherwise we fold and lose what we put in.
            raiser = cont & (u_raise < again / np.maximum(1.0 - fold, 1e-6))
            best_raiser = np.where(raiser, sim.opp, -1).max(axis=1)
            rows = np.where(raiser.any(axis=1) & (sim.hero <= best_raiser), -float(added), rows)
            values.append(float(rows.mean()))
        ev[("raise", target)] = min(values)
    return ev, equity


def pick(v, ev, margin):
    """Choose the highest-EV action, preferring passive play unless a raise
    beats it by `margin` chips."""
    if v.to_call > 0:
        passive_key = "call" if ev["call"] > ev["fold"] else "fold"
    else:
        passive_key = "check"
    passive_val = ev[passive_key]
    raises = [(val, key) for key, val in ev.items() if isinstance(key, tuple)]
    if raises:
        best_val, best_key = max(raises)
        if best_val > passive_val + margin:
            return ("raise", best_key[1])
    return (passive_key,)
