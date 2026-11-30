"""Frozen scoring rule PAGAT-BASIC-4P-2026.

Two partnerships, opposite seats: NS = {0, 2}, EW = {1, 3}. A partnership's
contract is the sum of its numeric bids; a nil bid adds nothing. A nil bidder is
scored independently at +100 (zero tricks) or -100 (one or more tricks).

The nil-interaction rule is the material one: a failed nil's tricks never count
towards the partner's contract but do count as bags. The guard below rejects a
constructed double-nil partnership (R6.4) and any bid outside 0..13.
"""

from __future__ import annotations

from typing import Iterable, Mapping, Sequence

PARTNERSHIPS = ((0, 2), (1, 3))
NAMES = ("NS", "EW")


class RuleError(ValueError):
    """A deal that violates the frozen rule set (double nil, bad bid, bad tricks)."""


def _bags_before(bags_before, name: str) -> int:
    if bags_before is None:
        return 0
    if isinstance(bags_before, Mapping):
        value = bags_before.get(name, 0)
    else:
        value = bags_before[0 if name == "NS" else 1]
    value = int(value)
    if not 0 <= value <= 9:
        raise RuleError(f"bags_before[{name}] out of range: {value}")
    return value


def contract_score(contract: int, tricks: int) -> int:
    """Contract points before the bag penalty, for integer tricks."""
    if tricks >= contract:
        return 10 * contract + (tricks - contract)
    return -10 * contract


def deal_bag_penalty(g0: int, bags_added: int) -> tuple[int, int]:
    """Return ``(penalty, bags_after)`` for an inherited bag count."""
    total = int(g0) + int(bags_added)
    return 100 * (total // 10), total % 10


def score_deal(
    bids: Sequence[int],
    tricks: Sequence[int],
    nil_seats: Iterable[int] = (),
    bags_before=None,
) -> dict:
    """Score one deal for both partnerships.

    Parameters
    ----------
    bids : sequence of four ints
        Per-seat bids, clockwise from North. 0 means nil; 1..13 numeric.
    tricks : sequence of four ints
        Tricks won by each seat; must sum to 13.
    nil_seats : iterable of seat indices
        Seats that bid nil. At most one per partnership.
    bags_before : mapping ``{"NS": g, "EW": g}`` or two-sequence
        Inherited bag count per partnership, 0..9 (default 0).

    Returns
    -------
    dict
        ``{"NS": {...}, "EW": {...}}`` with ``points`` (contract + nil, before
        the bag penalty), ``bags_added``, ``penalty``, ``bags_after``, ``net``.
    """
    bids = [int(b) for b in bids]
    tricks = [int(t) for t in tricks]
    if len(bids) != 4 or len(tricks) != 4:
        raise RuleError("four bids and four trick counts are required")
    for seat, bid in enumerate(bids):
        if not 0 <= bid <= 13:
            raise RuleError(f"bid out of range at seat {seat}: {bid}")
    if sum(tricks) != 13 or any(t < 0 for t in tricks):
        raise RuleError(f"tricks must be 13 non-negative counts: {tricks}")
    nil = {int(s) for s in nil_seats}
    if any(not 0 <= s <= 3 for s in nil):
        raise RuleError(f"bad nil seat: {nil}")
    for seat in nil:
        if bids[seat] != 0:
            raise RuleError(f"nil seat {seat} has a numeric bid {bids[seat]}")
    for seat, bid in enumerate(bids):
        if bid == 0 and seat not in nil:
            raise RuleError(f"seat {seat} bids 0 but is not declared nil")

    result: dict[str, dict] = {}
    for name, seats in zip(NAMES, PARTNERSHIPS):
        if all(seat in nil for seat in seats):
            raise RuleError(f"double nil is forbidden for {name}")
        contract = sum(bids[s] for s in seats if s not in nil)
        contract_tricks = sum(tricks[s] for s in seats if s not in nil)
        points = contract_score(contract, contract_tricks)
        bags_added = max(0, contract_tricks - contract)
        nil_points = 0
        for seat in seats:
            if seat in nil:
                nil_points += 100 if tricks[seat] == 0 else -100
                # A failed nil's tricks are bags; a successful nil adds none.
                bags_added += tricks[seat]
        penalty, bags_after = deal_bag_penalty(_bags_before(bags_before, name), bags_added)
        result[name] = {
            "points": points + nil_points,
            "bags_added": bags_added,
            "penalty": penalty,
            "bags_after": bags_after,
            "net": points + nil_points - penalty,
        }
    return result
