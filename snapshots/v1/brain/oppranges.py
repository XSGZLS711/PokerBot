"""Turn what an opponent did this hand (plus their stats) into a range.

A range is described as (lo, hi, keep): the opponent's hole cards lie in the
preflop percentile band [lo, hi] (0 = best hand), and on the current board
they continue with only the strongest `keep` fraction of that band.
"""


def _clamp(x, lo, hi):
    return lo if x < lo else hi if x > hi else x


# How much wider/narrower a player opens given how many live players act
# after them (late position opens wider than early position).
_OPEN_POSITION = {0: 1.0, 1: 1.3, 2: 1.3, 3: 1.0, 4: 0.8, 5: 0.65, 6: 0.6, 7: 0.55, 8: 0.5}


def open_position_factor(behind):
    return _OPEN_POSITION.get(behind, 0.5)


def preflop_actions(history):
    """seat -> [(kind, raises_before_this_action, amount)] for the preflop street."""
    out = {}
    raises = 0
    for street, seat, kind, amount in history:
        if street != "preflop":
            continue
        out.setdefault(seat, []).append((kind, raises, amount))
        if kind == "raise":
            raises += 1
    return out


def preflop_band(v, seat, stats, acts=None):
    """(lo, hi) preflop percentile band for an opponent."""
    acts = acts if acts is not None else preflop_actions(v.history)
    mine = acts.get(seat, [])
    raises = [a for a in mine if a[0] == "raise"]
    behind = max(0, v.n - 1 - v.pre_order(seat))
    if raises:
        level = raises[-1][1] + 1  # 1 = open raise, 2 = 3-bet, ...
        if level == 1:
            hi = stats.open_rate() * open_position_factor(behind)
            return 0.0, _clamp(hi, 0.04, 0.95)
        if level == 2:
            return 0.0, _clamp(stats.threebet_rate() * 1.1, 0.025, 0.22)
        return 0.0, _clamp(stats.threebet_rate() * 0.5, 0.012, 0.08)
    calls = [a for a in mine if a[0] == "call"]
    if calls:
        before = calls[-1][1]
        hi = stats.vpip_rate()
        if before == 0:  # limp
            return 0.05, _clamp(hi * 1.05, 0.15, 0.95)
        if before == 1:
            return 0.03, _clamp(hi * 0.85, 0.08, 0.80)
        return 0.02, _clamp(min(hi * 0.6, 0.22), 0.05, 0.22)
    return 0.0, 1.0


def postflop_keep(v, seat, stats):
    """Fraction of their preflop band an opponent still plays on this board."""
    keep = 1.0
    bet_on_street = {}
    for street, s, kind, amount in v.history:
        if street == "preflop":
            continue
        if kind == "raise":
            if s == seat:
                if bet_on_street.get(street):  # a raise over someone's bet
                    keep *= _clamp(stats.raise_vs_bet() * 2.5, 0.10, 0.45)
                else:  # an opening bet
                    keep *= _clamp(stats.bet_rate() * 0.9, 0.15, 0.85)
            bet_on_street[street] = True
        elif kind == "call" and s == seat:
            keep *= _clamp(1.0 - stats.fold_to_bet() - 0.5 * stats.raise_vs_bet(), 0.30, 0.90)
    return max(keep, 0.05)
