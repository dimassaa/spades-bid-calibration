"""Bidding: Monte Carlo trick estimates, nil policy, arbitration, bias.

Each seat bids from its own 13 cards. Draw ``K`` layouts of the 39 unseen
cards, play each to the end under level A with the bidder leading trick 1, and
use the bidder's mean tricks ``mu_hat`` and zero-trick rate ``p0``. The same
draws feed the nil decision and the split-half stability check.

The nil decision compares the expected score of a nil against the best numeric
bid on the same samples, with the partner's contract held at its sample mean.
Arbitration (SPEC 3.5) runs before any bias, so at most one partner can bid
nil; the loser bids numeric with at least 1, which makes double nil
unrepresentable (R6.4).
"""

from __future__ import annotations

import numpy as np

from .cards import hand_masks
from .play import play_batch

PARTNERS = ((0, 2), (1, 3))


def _chunk_masks(chunk: np.ndarray) -> np.ndarray:
    """Convert ``(K, 13)`` card ids into ``(K, 4)`` suit masks."""
    k = chunk.shape[0]
    out = np.zeros((k, 4), dtype=np.uint16)
    suits = chunk // 13
    ranks = (chunk % 13).astype(np.uint16)
    rows = np.arange(k)
    for suit in range(4):
        bits = np.where(suits == suit, np.left_shift(np.uint16(1), ranks), np.uint16(0))
        out[:, suit] = np.bitwise_or.reduce(bits.astype(np.uint16), axis=1)
    return out


def draw_layouts(hand, K: int, rng: np.random.Generator, seat: int) -> np.ndarray:
    """Return ``(K, 4, 4)`` layouts of the unseen cards around ``hand``.

    ``hand`` is a ``(4,)`` suit-mask row. The three unseen chunks go clockwise
    from the bidder, so the layout is uniform over 13/13/13 assignments.
    """
    hand = np.asarray(hand, dtype=np.uint16)
    if hand.ndim == 2:
        hand = hand[seat]
    hand = hand.reshape(4)
    own = set()
    for suit in range(4):
        bits = int(hand[suit])
        for rank in range(13):
            if bits >> rank & 1:
                own.add(suit * 13 + rank)
    rest = np.array([c for c in range(52) if c not in own], dtype=np.int16)
    if rest.size != 39:
        raise ValueError("a bidding hand must contain exactly 13 cards")
    cards = np.tile(rest, (K, 1))
    rows = np.arange(K)
    for i in range(38, 0, -1):
        j = rng.integers(0, i + 1, size=K)
        swap = cards[rows, i].copy()
        cards[rows, i] = cards[rows, j]
        cards[rows, j] = swap
    hands = np.zeros((K, 4, 4), dtype=np.uint16)
    hands[:, seat] = hand
    order = [(seat + 1) % 4, (seat + 2) % 4, (seat + 3) % 4]
    for chunk_index, other in enumerate(order):
        hands[:, other] = _chunk_masks(cards[:, chunk_index * 13 : (chunk_index + 1) * 13])
    return hands


def mc_tricks_all(hand, K: int, rng: np.random.Generator, seat: int, level: str = "A", contracts=None) -> np.ndarray:
    """Return ``(K, 4)`` trick counts, with ``seat`` leading trick 1."""
    hands = draw_layouts(hand, K, rng, seat)
    return play_batch(hands, np.full(K, seat), level=level, contracts=contracts)


def mc_tricks(hand, K: int, rng: np.random.Generator, seat: int, level: str = "A") -> np.ndarray:
    """Return the bidder's ``K`` simulated trick counts."""
    return mc_tricks_all(hand, K, rng, seat, level=level)[:, seat]


def _contract_points(contract, tricks):
    contract = np.asarray(contract)
    tricks = np.asarray(tricks)
    return np.where(tricks >= contract, 9 * contract + tricks, -10 * contract)


def nil_gap(self_tricks: np.ndarray, partner_tricks: np.ndarray) -> dict:
    """Compare nil with the best numeric bid on one seat's samples.

    Returns ``gap = EV_nil - EV_num`` and the estimates that feed the bid.
    Both expectations use the partner's sample-mean contract, the only partner
    information a simultaneously bidding seat can approximate.
    """
    self_tricks = np.asarray(self_tricks)
    partner_tricks = np.asarray(partner_tricks)
    mu = float(self_tricks.mean())
    p0 = float((self_tricks == 0).mean())
    c_partner = int(np.clip(np.rint(partner_tricks.mean()), 1, 13))
    n_star = int(np.clip(np.rint(mu), 1, 13))
    ev_nil = 100.0 * p0 - 100.0 * (1.0 - p0) + float(
        _contract_points(c_partner, partner_tricks).mean()
    )
    ev_num = float(_contract_points(c_partner + n_star, partner_tricks + self_tricks).mean())
    return {
        "gap": ev_nil - ev_num,
        "mu_hat": mu,
        "p0": p0,
        "c_partner": c_partner,
        "n_star": n_star,
        "ev_nil": ev_nil,
        "ev_num": ev_num,
    }


def policy_bid(hand, K: int, rng: np.random.Generator, seat: int) -> tuple[int, float, float]:
    """Numeric bid ``clamp(round_half_even(mu_hat), 1, 13)`` plus estimates."""
    own = mc_tricks(hand, K, rng, seat)
    mu = float(own.mean())
    p0 = float((own == 0).mean())
    bid = int(np.clip(np.rint(mu), 1, 13))
    return bid, mu, p0


def nil_decisions(tricks_all) -> dict:
    """Decide nil per seat and arbitrate each partnership.

    ``tricks_all[seat]`` is that seat's ``(K, 4)`` sample matrix. Returns a dict
    with per-seat decision records and the final ``nil_seats`` set.
    """
    records = {}
    for seat in range(4):
        partner = (seat + 2) % 4
        samples = tricks_all[seat]
        records[seat] = nil_gap(samples[:, seat], samples[:, partner])
        records[seat]["prefers_nil"] = records[seat]["gap"] > 0.0

    nil_seats: set[int] = set()
    for first, second in PARTNERS:
        a = records[first]["prefers_nil"]
        b = records[second]["prefers_nil"]
        if a and b:
            gap_a = records[first]["gap"]
            gap_b = records[second]["gap"]
            winner = first if gap_a > gap_b else second if gap_b > gap_a else min(first, second)
            nil_seats.add(winner)
        elif a:
            nil_seats.add(first)
        elif b:
            nil_seats.add(second)
    for seat in range(4):
        records[seat]["nil"] = seat in nil_seats
    return {"seats": records, "nil_seats": nil_seats}


def bids_from_records(records) -> list[int]:
    """Numeric bids for non-nil seats, 0 for the single nil seat per side."""
    bids = []
    for seat in range(4):
        record = records[seat]
        if record["nil"]:
            bids.append(0)
        else:
            bids.append(int(np.clip(np.rint(record["mu_hat"]), 1, 13)))
    return bids


def apply_bias(bids, b: int) -> dict:
    """Shift each numeric NS bid by ``b`` independently and clamp to 1..13.

    EW is untouched. The realised contract shift ``delta_contract`` is the sum
    over NS seats of the numeric bid change; a nil seat keeps 0 and a clamp can
    make it smaller than ``2b`` (or ``b`` with one nil).
    """
    bids = [int(x) for x in bids]
    shifted = list(bids)
    for seat in (0, 2):
        if shifted[seat] > 0:
            shifted[seat] = int(np.clip(shifted[seat] + int(b), 1, 13))
    before = sum(bids[s] for s in (0, 2) if bids[s] > 0)
    after = sum(shifted[s] for s in (0, 2) if shifted[s] > 0)
    return {"bids": shifted, "delta_contract": after - before}


def split_half_agreement(tricks_all) -> dict:
    """Per-seat disagreement of ``round(mu_hat)`` between the two K/2 halves."""
    agree = 0
    total = 0
    for seat in range(4):
        samples = np.asarray(tricks_all[seat])
        k = samples.shape[0]
        if k < 2:
            continue
        half = k // 2
        mu_a = samples[:half, seat].mean()
        mu_b = samples[half : 2 * half, seat].mean()
        agree += int(np.rint(mu_a) == np.rint(mu_b))
        total += 1
    return {"agree": agree, "total": total}
