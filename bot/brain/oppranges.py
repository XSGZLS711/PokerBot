"""Turn what an opponent did this hand (plus their stats) into a range.

A range is described as (lo, hi, keep): the opponent's hole cards lie in the
preflop percentile band [lo, hi] (0 = best hand), and on the current board
they continue with only the strongest `keep` fraction of that band.
"""

from .params import P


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


def preflop_band(v, seat, stats, acts=None, widen=True):
    """(lo, hi) preflop percentile band for an opponent.

    With widen=True (used to sample his possible hands) the band is widened for how loosely real
    bots pick hands. With widen=False it is the plain stats-based range, which is what our own
    call/3-bet thresholds were calibrated against.
    """
    lo, hi = _raw_band(v, seat, stats, acts)
    if widen and hi < 1.0:
        hi = min(1.0, hi * P["band_widen"] + (P["band_widen"] - 1.0) * 0.03)
    return lo, hi


def _raw_band(v, seat, stats, acts=None):
    """The band implied directly by the opponent's stats and line."""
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


def bet_sizes(v, sb, bb):
    """Replay the hand: for every action in v.history, (pot_before, chips_added).

    Lets us tell a small bet from a big one when reading an opponent's range.
    """
    n = v.n
    if n == 2:
        sb_seat, bb_seat = v.button, (v.button + 1) % 2
    else:
        sb_seat, bb_seat = (v.button + 1) % n, (v.button + 2) % n
    pot = sb + bb
    bets = [0] * n
    bets[sb_seat], bets[bb_seat] = sb, bb
    street = "preflop"
    out = []
    for st, seat, kind, amount in v.history:
        if st != street:
            street, bets = st, [0] * n
        added = 0
        if kind == "raise":
            added = amount - bets[seat]
            bets[seat] = amount
        elif kind == "call":
            added = amount
            bets[seat] += amount
        out.append((pot, added))
        pot += added
    return out


def size_multiplier(ratio):
    """Bigger bets come from narrower ranges: <1 for big bets, >1 for small ones."""
    return _clamp((P["size_ref"] / max(ratio, 0.15)) ** P["size_pow"], P["size_lo"], P["size_hi"])


def postflop_keep(v, seat, stats, sizes=None):
    """What an opponent still plays on this board, as (keep, skip).

    keep: fraction of their preflop band they continue with (the strongest holdings)
    skip: fraction of the very strongest holdings they would have bet instead of
          checking, so a check from a habitual bettor caps his range
    """
    keep = 1.0
    not_capped = 1.0
    bet_on_street = {}
    narrowed = 0  # actions so far that narrowed this opponent's range

    def narrow(factor):
        # Strength is correlated from street to street: the hands that bet the flop are
        # mostly the ones that bet the turn, so later narrowing counts for less than
        # treating each action as independent would suggest.
        nonlocal keep, narrowed
        keep *= factor if narrowed == 0 else factor ** P["keep_repeat"]
        narrowed += 1

    for i, (street, s, kind, amount) in enumerate(v.history):
        if street == "preflop":
            continue
        if kind == "raise":
            if s == seat:
                mult = 1.0
                if sizes is not None:
                    pot_before, added = sizes[i]
                    mult = size_multiplier(added / max(pot_before, 1))
                if bet_on_street.get(street):  # a raise over someone's bet
                    narrow(_clamp(stats.raise_vs_bet() * 2.5 * mult, 0.10, 0.45))
                else:  # an opening bet
                    narrow(_clamp(stats.bet_rate() * P["keep_bet"] * mult, 0.12, 0.90))
            bet_on_street[street] = True
        elif kind == "call" and s == seat:
            narrow(_clamp(1.0 - stats.fold_to_bet() - 0.5 * stats.raise_vs_bet(), 0.30, 0.90))
        elif kind == "check" and s == seat and P["check_cap"] > 0:
            # a habitual bettor who checks has given up the top of his range
            not_capped *= 1.0 - _clamp(stats.bet_rate() - 0.35, 0.0, 0.5) * P["check_cap"]
    return max(keep, 0.05), 1.0 - not_capped
