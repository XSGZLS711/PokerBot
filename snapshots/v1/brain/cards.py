"""Card helpers and the 1326 two-card combos.

A card is an int 0..51: rank = c % 13 (0 = deuce, 12 = ace), suit = c // 13
in the order c d h s. This matches the macpoker engine's own layout, so the
card strings the engine sends ("As", "Td") map directly with `parse`.

Every two-card combo has an id 0..1325. Combos are also grouped into the 169
strategically distinct starting-hand classes (pairs, suited, offsuit).
"""

import numpy as np

RANKS = "23456789TJQKA"
SUITS = "cdhs"


def parse(card_str):
    """'As' -> int card."""
    return SUITS.index(card_str[1]) * 13 + RANKS.index(card_str[0])


def parse_all(card_strs):
    return [parse(c) for c in card_strs]


def card_name(card):
    return RANKS[card % 13] + SUITS[card // 13]


# --- combos ------------------------------------------------------------------

_A, _B = np.triu_indices(52, k=1)
COMBO_A = _A.astype(np.int16)
COMBO_B = _B.astype(np.int16)
N_COMBOS = len(COMBO_A)  # 1326

COMBO_ID = np.full((52, 52), -1, dtype=np.int16)
COMBO_ID[_A, _B] = np.arange(N_COMBOS)
COMBO_ID[_B, _A] = np.arange(N_COMBOS)

# bitmask of the two cards in each combo (int64: 52 bits)
COMBO_MASK = (np.int64(1) << COMBO_A.astype(np.int64)) | (np.int64(1) << COMBO_B.astype(np.int64))


def cards_mask(cards):
    """Bitmask with a bit set for each card."""
    m = 0
    for c in cards:
        m |= 1 << int(c)
    return np.int64(m)


def class_key(a, b):
    """Dense 0..168 id of the starting-hand class of two cards.

    hi*13+lo for pairs and suited hands, lo*13+hi for offsuit hands.
    """
    ra, rb = a % 13, b % 13
    hi, lo = (ra, rb) if ra >= rb else (rb, ra)
    suited = (a // 13) == (b // 13)
    return hi * 13 + lo if (suited or hi == lo) else lo * 13 + hi


COMBO_CLASS = np.array(
    [class_key(int(a), int(b)) for a, b in zip(COMBO_A, COMBO_B)], dtype=np.int16
)


def class_name(key):
    """Readable name of a class id, e.g. 'AKs', 'T9o', 'QQ'."""
    r1, r2 = divmod(int(key), 13)
    if r1 == r2:
        return RANKS[r1] * 2
    if r1 > r2:
        return RANKS[r1] + RANKS[r2] + "s"
    return RANKS[r2] + RANKS[r1] + "o"
