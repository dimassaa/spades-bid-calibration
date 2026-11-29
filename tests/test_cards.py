import random

import numpy as np

from spadescal.cards import (
    HIGH,
    LOW,
    POP,
    card_id,
    format_card,
    hand_masks,
    mask_cards,
    parse_card,
    split_card,
)


def test_cards_mask_roundtrip():
    rng = random.Random(20261129)
    deck = list(range(52))
    rng.shuffle(deck)
    hands = [deck[0:13], deck[13:26], deck[26:39], deck[39:52]]
    masks = hand_masks(hands)
    assert masks.shape == (4, 4)
    assert masks.dtype == np.uint16
    for seat in range(4):
        assert POP[masks[seat]].sum() == 13
        assert set(mask_cards(masks[seat])) == set(hands[seat])


def test_card_encoding_roundtrip():
    assert card_id(3, 12) == 51
    for cid in range(52):
        suit, rank = split_card(cid)
        assert card_id(suit, rank) == cid
        assert parse_card(format_card(cid)) == cid
    assert parse_card("D10") == parse_card("DT")


def test_bit_tables_agree_with_python():
    for mask in range(1 << 13):
        bits = [r for r in range(13) if mask >> r & 1]
        assert POP[mask] == len(bits)
        assert LOW[mask] == (bits[0] if bits else 13)
        assert HIGH[mask] == (bits[-1] if bits else -1)
