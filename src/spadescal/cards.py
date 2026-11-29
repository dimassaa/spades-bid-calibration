"""Card encoding and hand masks for four-player partnership Spades.

The frozen variant uses one 52-card pack, ``suit in {0=C, 1=D, 2=H, 3=S}`` and
``rank in 0..12`` (0 = deuce, 12 = ace), with ``card_id = 13*suit + rank``.
Hands are stored as one 13-bit mask per suit, which makes the vectorised play
engine cheap: a card is a single set bit and the rank order is the bit order.
"""

from __future__ import annotations

import numpy as np

SUITS = ("C", "D", "H", "S")
RANK_CHARS = "23456789TJQKA"
RANK_OF = {ch: i for i, ch in enumerate(RANK_CHARS)}
SUIT_OF = {ch: i for i, ch in enumerate(SUITS)}
NS = 0
EW = 1

_MASK13 = 0x1FFF
#: Number of set bits for every 13-bit mask; avoids a numpy version dependency.
POP = np.array([bin(i).count("1") for i in range(1 << 13)], dtype=np.int8)
#: Lowest set-bit index (13 when the mask is empty).
LOW = np.array([(i & -i).bit_length() - 1 if i else 13 for i in range(1 << 13)], dtype=np.int8)
#: Highest set-bit index (-1 when the mask is empty).
HIGH = np.array([i.bit_length() - 1 for i in range(1 << 13)], dtype=np.int8)
#: GT[r, mask] keeps the bits strictly above rank r; used for "cheapest winner".
GT = np.zeros((13, 1 << 13), dtype=np.uint16)
for _r in range(13):
    _keep = _MASK13 & ~((1 << (_r + 1)) - 1)
    GT[_r] = np.arange(1 << 13, dtype=np.uint16) & np.uint16(_keep)


def card_id(suit: int, rank: int) -> int:
    """Return the integer card id for a validated suit and rank."""
    if not 0 <= suit <= 3:
        raise ValueError(f"suit out of range: {suit}")
    if not 0 <= rank <= 12:
        raise ValueError(f"rank out of range: {rank}")
    return 13 * suit + rank


def split_card(cid: int) -> tuple[int, int]:
    """Return ``(suit, rank)`` for a card id."""
    if not 0 <= cid <= 51:
        raise ValueError(f"card id out of range: {cid}")
    return divmod(cid, 13)


def parse_card(text: str) -> int:
    """Parse a compact card such as ``"S5"``, ``"HT"`` or ``"D10"``."""
    text = text.strip().upper()
    if len(text) < 2 or text[0] not in SUIT_OF:
        raise ValueError(f"bad card: {text!r}")
    rank_text = text[1:]
    if rank_text == "10":
        rank_text = "T"
    if rank_text not in RANK_OF:
        raise ValueError(f"bad rank: {text!r}")
    return card_id(SUIT_OF[text[0]], RANK_OF[rank_text])


def format_card(cid: int) -> str:
    """Inverse of :func:`parse_card` (10 is rendered as ``T``)."""
    suit, rank = split_card(cid)
    return f"{SUITS[suit]}{RANK_CHARS[rank]}"


def hand_masks(hands) -> np.ndarray:
    """Convert four sequences of card ids into a ``(4, 4)`` suit-mask array.

    Row = seat (N, E, S, W), column = suit (C, D, H, S). Each entry is a
    13-bit rank mask. Duplicate cards or wrong counts raise ``ValueError`` so a
    fixture cannot silently score an impossible deal.
    """
    masks = np.zeros((4, 4), dtype=np.uint16)
    seen: set[int] = set()
    if len(hands) != 4:
        raise ValueError("exactly four hands are required")
    for seat, hand in enumerate(hands):
        cards = list(hand)
        if len(cards) != 13:
            raise ValueError(f"seat {seat} has {len(cards)} cards")
        for cid in cards:
            cid = int(cid)
            if cid in seen:
                raise ValueError(f"duplicate card id {cid}")
            seen.add(cid)
            suit, rank = split_card(cid)
            masks[seat, suit] |= np.uint16(1 << rank)
    return masks


def mask_cards(mask_row) -> list[int]:
    """Return the sorted card ids present in one seat's ``(4,)`` suit masks."""
    out: list[int] = []
    for suit in range(4):
        bits = int(mask_row[suit])
        rank = 0
        while bits:
            if bits & 1:
                out.append(card_id(suit, rank))
            bits >>= 1
            rank += 1
    return out
