from __future__ import annotations

import numpy as np

from spadescal.cards import parse_card
from spadescal.play import State, legal_moves
from spadescal.play_c import policy_c_action, sure_winners


def masks_from(spec: dict[int, str]) -> np.ndarray:
    """Build a (4,4) mask array from ``{seat: "S5 H2 ..."}`` (test helper)."""
    masks = np.zeros((4, 4), dtype=np.uint16)
    for seat, text in spec.items():
        for token in text.split():
            cid = parse_card(token)
            masks[seat, cid // 13] |= np.uint16(1 << (cid % 13))
    return masks


def test_sure_winners_contiguous_top():
    masks = masks_from({0: "SA SK SQ", 1: "SJ ST", 2: "H2", 3: "D2"})
    played = np.zeros((4, 4), dtype=np.uint16)
    assert sure_winners(masks, played, 0) == 3


def test_sure_winners_gap_breaks_run():
    # NS hold A and Q but not K; the run stops at the missing king.
    masks = masks_from({0: "SA SQ SJ", 1: "SK ST", 2: "H2", 3: "D2"})
    played = np.zeros((4, 4), dtype=np.uint16)
    assert sure_winners(masks, played, 0) == 1


def test_policy_c_picks_points_maximiser():
    # NS need one more trick (contract 2, one trick won). Cashing the spade ace
    # makes the contract; pitching the club lets East win the trick instead.
    masks = masks_from({0: "SA C2", 1: "SK C3", 2: "H2", 3: "H3"})
    state = State(masks, leader=0, contracts=(3, 0), tricks=[2, 0, 0, 0])
    state.broken = True  # spades are already broken, so the ace may be led
    assert policy_c_action(state) == parse_card("SA")


def test_policy_c_cashes_top_spade_when_need_positive():
    # Same shape, but the contract is 3 and no trick is banked yet: the sure
    # winner is still the points-maximising lead.
    masks = masks_from({0: "SA H2", 1: "SK C3", 2: "C2", 3: "H3"})
    state = State(masks, leader=0, contracts=(3, 0), tricks=[0, 0, 0, 0])
    state.broken = True
    assert policy_c_action(state) == parse_card("SA")


def test_policy_c_tie_break_lowest_card():
    # C2 and C3 both lose to East's C4 and leave the same position; the lower
    # card id must win the tie.
    masks = masks_from({0: "C2 C3", 1: "C4", 2: "C5", 3: "C6"})
    state = State(masks, leader=0, contracts=(1, 0))
    assert policy_c_action(state) == parse_card("C2")


def test_policy_c_is_deterministic():
    masks = masks_from({0: "SA SK C2", 1: "SQ SJ C3", 2: "H2 H3", 3: "D2 D3"})
    first = State(masks, leader=0, contracts=(2, 1))
    second = State(masks, leader=0, contracts=(2, 1))
    assert policy_c_action(first) == policy_c_action(second)
