"""Level C: one-ply search with the points evaluator (SPEC 3.2).

For every legal card the searcher plays it, completes the trick with level-B
play for the remaining seats, and evaluates the resulting position by

    V = S(c_own, min(13, tricks_own + SW_own), g0_own)
      - S(c_opp, min(13, tricks_opp + SW_opp), g0_opp)

where ``SW`` counts sure winners: the contiguous run of the highest unplayed
ranks of each suit held by the partnership. Ruffs are ignored in ``SW`` by
construction (SPEC 3.7 row 5), so C is weaker than a correct evaluator and the
H5 contrast is attenuated, never inflated.
"""

from __future__ import annotations

import numpy as np

from .play import State, legal_moves, policy_b
from .scoring import contract_score, deal_bag_penalty

_MASK13 = 0x1FFF


def sure_winners(masks, played, partnership: int) -> int:
    """Count the partnership's contiguous top unplayed ranks, suit by suit."""
    seats = (partnership, partnership + 2)
    total = 0
    for suit in range(4):
        played_suit = 0
        for seat in range(4):
            played_suit |= int(played[seat, suit])
        unplayed = _MASK13 & ~played_suit
        if not unplayed:
            continue
        held = int(masks[seats[0], suit]) | int(masks[seats[1], suit])
        for rank in range(12, -1, -1):
            if not (unplayed >> rank) & 1:
                continue
            if (held >> rank) & 1:
                total += 1
            else:
                break
    return total


def _evaluated_score(contract: int, tricks: int, g0: int) -> int:
    points = contract_score(contract, min(13, tricks))
    bags = max(0, min(13, tricks) - contract)
    penalty, _ = deal_bag_penalty(g0, bags)
    return points - penalty


def evaluate_position(state: State, actor: int) -> float:
    """Return V for ``actor``'s partnership on the current (post-trick) position."""
    parity = actor % 2
    opp = 1 - parity
    own_tricks = int(state.tricks[parity]) + int(state.tricks[parity + 2])
    opp_tricks = int(state.tricks[opp]) + int(state.tricks[opp + 2])
    sw_own = sure_winners(state.hands, state.played, parity)
    sw_opp = sure_winners(state.hands, state.played, opp)
    own = _evaluated_score(int(state.contracts[parity]), own_tricks + sw_own, int(state.bags[parity]))
    other = _evaluated_score(int(state.contracts[opp]), opp_tricks + sw_opp, int(state.bags[opp]))
    return float(own - other)


def policy_c_action(state: State) -> int:
    """Return the legal card maximising V; ties go to the lowest card id."""
    actor = state.actor
    legal = legal_moves(state)
    if not legal:
        raise ValueError("no legal card in state")
    best_card = None
    best_value = None
    for card in legal:
        trial = state.copy()
        trial.play(card)
        while trial.trick:
            trial.play(policy_b(trial))
        value = evaluate_position(trial, actor)
        if best_value is None or value > best_value or (value == best_value and card < best_card):
            best_value = value
            best_card = card
    return int(best_card)


def play_c(hands, leader: int = 0, contracts=None, bags=(0, 0)) -> list[int]:
    """Play one deal with level C for every seat; return trick counts."""
    state = State(hands, leader, (0, 0) if contracts is None else contracts, bags=bags)
    while sum(state.tricks) < 13:
        state.play(policy_c_action(state))
    return [int(t) for t in state.tricks]
