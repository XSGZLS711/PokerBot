"""Tunable constants in one place.

These are the shipped values. During development, brain/_devtune.py (which is
not part of the upload) can override them from the environment for experiments.
"""

P = {
    # preflop
    "open_scale": 1.0,    # multiplies every open-raise range
    "t3_k": 0.24,         # 3-bet range as a fraction of the raiser's range
    "call_k_ip": 0.60,    # calling range vs a raise, in position
    "call_k_oop": 0.45,   # ... out of position
    "t4_k": 0.20,         # 4-bet range as a fraction of the 3-bettor's range
    "bluff3": 0.0,        # 1 = 3-bet bluff playable hands against openers who fold to 3-bets
    "bluff3_freq": 0.7,   # how often we take such a spot
    "pre_ev_call": 0.0,   # 1 = price preflop calls with the simulator instead of a fixed range
    "pre_real": 1.0,      # scales preflop equity realisation in that pricing
    "pre_squeeze": 0.03,  # equity haircut per player still to act behind us
    # postflop EV engine
    "real_ip": 0.96,      # equity realisation in position
    "real_oop": 0.90,     # ... out of position
    "margin_rel": 0.025,  # raise must beat passive play by this fraction of the pot ...
    "margin_abs": 0.4,    # ... plus this many chips
    "bluff_mult": 2.5,    # margin multiplier when equity < 0.30
    "fold_trust": 0.6,    # pessimistic scaling of opponents' fold rates
    "agg_fold": 0.6,      # fold-rate scale for an opponent who already bet this street
    "keep_bet": 0.9,      # scales the share of range an opponent bets with
    "check_cap": 1.0,     # >0: an opponent who checks when he could bet has a capped range (scales how much)
    "keep_repeat": 1.0,   # exponent on 2nd+ narrowing from the same opponent (<1: repeated bets come from the same hands)
    "size_pow": 0.45,     # how strongly bet size narrows an opponent's range
    "runouts": 8.0,       # random runouts used to rank an opponent hand's strength on a flop/turn
    "pool_sample": 260.0, # candidate hands sampled per opponent range
    "aggression": 1.0,    # global multiplier on preflop thresholds and raise margins
    "debug": 0.0,         # 1 = print decisions to stderr (dev only)
}

try:
    from . import _devtune  # development-only; absent from the tournament upload
    _devtune.apply(P)
except ImportError:
    pass
