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
    # priors for opponents we have not seen much of (typical-bot behaviour)
    "prior_vpip": 0.22,
    "prior_open": 0.26,
    "prior_3bet": 0.04,
    "prior_fold_pre": 0.84,
    "prior_fold_bet": 0.47,
    "prior_bet": 0.56,
    # postflop EV engine
    "real_ip": 0.96,      # equity realisation in position
    "real_oop": 0.90,     # ... out of position
    "margin_rel": 0.025,  # raise must beat passive play by this fraction of the pot ...
    "margin_abs": 0.4,    # ... plus this many chips
    "raise_bet_pen": 0.25, # extra margin (fraction of pot) a raise over someone's bet must beat calling by
    "bluff_mult": 2.5,    # margin multiplier when equity < 0.30
    "fold_trust": 0.6,    # pessimistic scaling of opponents' fold rates
    "agg_fold": 0.6,      # fold-rate scale for an opponent who already bet this street
    "keep_bet": 1.3,      # scales the share of range an opponent bets with
    "check_cap": 1.0,     # >0: an opponent who checks when he could bet has a capped range (scales how much)
    "band_widen": 2.0,    # widens every opponent's preflop range (real bots play a looser mix than "top X%")
    "keep_repeat": 0.3,   # exponent on 2nd+ narrowing from the same opponent (<1: repeated bets come from the same hands)
    "size_pow": 1.0,     # how strongly bet size narrows an opponent's range
    "size_ref": 0.5,      # bet size (fraction of pot) at which size does not change the range
    "size_lo": 0.3,       # floor of that multiplier (very large bets)
    "size_hi": 1.5,       # ceiling (very small bets)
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
