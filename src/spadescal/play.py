"""Deterministic card-play policies A (GRD) and B (RBP).

``play_batch`` is the vectorised engine used by the experiment: K independent
playouts of the same level are advanced together with numpy masks. ``play_scalar``
is an independent, deliberately literal implementation of the same rules; the
random-deal agreement test is what keeps the vectorisation honest.

Cheapest card = lowest rank, suit ties C < D < H < S, then lowest card id.
Level A never reads a contract. Level B tracks tricks and the partnership
contract and follows the frozen ladder in SPEC section 3.2.
"""

from __future__ import annotations

import numpy as np

from .cards import GT, HIGH, LOW, POP

LEVELS = ("A", "B", "C")


def _parity(seat):
    return seat % 2


class State:
    """Scalar mutable state for one playout (also used by the level-C search)."""

    __slots__ = ("hands", "played", "leader", "contracts", "bags", "tricks", "broken", "trick", "win")

    def __init__(self, hands, leader=0, contracts=(0, 0), bags=(0, 0), tricks=None):
        self.hands = np.array(hands, dtype=np.uint16, copy=True)
        self.played = np.zeros((4, 4), dtype=np.uint16)
        self.leader = int(leader)
        self.contracts = np.array(contracts, dtype=int)
        self.bags = np.array(bags, dtype=int)
        self.tricks = np.zeros(4, dtype=int) if tricks is None else np.array(tricks, dtype=int)
        self.broken = False
        self.trick: list[tuple[int, int, int]] = []
        self.win: tuple[int, int, int] | None = None

    def copy(self):
        out = State.__new__(State)
        out.hands = self.hands.copy()
        out.played = self.played.copy()
        out.leader = self.leader
        out.contracts = self.contracts.copy()
        out.bags = self.bags.copy()
        out.tricks = self.tricks.copy()
        out.broken = self.broken
        out.trick = list(self.trick)
        out.win = self.win
        return out

    @property
    def actor(self) -> int:
        return (self.leader + len(self.trick)) % 4

    def legal_cards(self) -> list[int]:
        return legal_moves(self)

    def play(self, cid: int) -> None:
        actor = self.actor
        suit, rank = divmod(int(cid), 13)
        bit = np.uint16(1 << rank)
        if not self.hands[actor, suit] & bit:
            raise ValueError(f"seat {actor} does not hold card {cid}")
        self.hands[actor, suit] &= np.uint16(~bit)
        self.played[actor, suit] |= bit
        self.trick.append((actor, suit, rank))
        if suit == 3:
            self.broken = True
        if self.win is None:
            self.win = (actor, suit, rank)
        else:
            _, ws, wr = self.win
            if (suit == ws and rank > wr) or (suit == 3 and ws != 3):
                self.win = (actor, suit, rank)
        if len(self.trick) == 4:
            winner = self.win[0]
            self.tricks[winner] += 1
            self.leader = winner
            self.trick = []
            self.win = None


def _seat_masks(hand) -> list[int]:
    return [int(hand[s]) for s in range(4)]


def _low_rank(mask: int) -> int:
    return (mask & -mask).bit_length() - 1


def _high_rank(mask: int) -> int:
    return mask.bit_length() - 1


def _cheapest(hand) -> int:
    best = None
    for suit in range(4):
        mask = int(hand[suit])
        if not mask:
            continue
        key = (_low_rank(mask), suit)
        if best is None or key < best[0]:
            best = (key, suit)
    return best[1] * 13 + _low_rank(int(hand[best[1]]))


def _lowest_of(hand, suit: int) -> int:
    return suit * 13 + _low_rank(int(hand[suit]))


def _shortest_side(hand) -> int | None:
    best = None
    for suit in range(3):
        mask = int(hand[suit])
        if not mask:
            continue
        key = (bin(mask).count("1"), suit)
        if best is None or key < best[0]:
            best = (key, suit)
    return None if best is None else best[1]


def _longest_side(hand) -> int | None:
    best = None
    for suit in range(3):
        mask = int(hand[suit])
        if not mask:
            continue
        key = (-bin(mask).count("1"), suit)
        if best is None or key < best[0]:
            best = (key, suit)
    return None if best is None else best[1]


def _beats(suit: int, rank: int, win) -> bool:
    _, ws, wr = win
    return (suit == ws and rank > wr) or (suit == 3 and ws != 3)


def legal_moves(state: State, actor: int | None = None) -> list[int]:
    """Return legal card ids for the next actor (follow suit or any card)."""
    actor = state.actor if actor is None else actor
    hand = state.hands[actor]
    if not state.trick:
        if state.broken or not (int(hand[0]) or int(hand[1]) or int(hand[2])):
            suits = range(4)
        else:
            suits = range(3)
    else:
        led = state.trick[0][1]
        suits = (led,) if int(hand[led]) else range(4)
    out: list[int] = []
    for suit in suits:
        bits = int(hand[suit])
        rank = 0
        while bits:
            if bits & 1:
                out.append(suit * 13 + rank)
            bits >>= 1
            rank += 1
    return out


def _need(state: State, actor: int) -> int:
    parity = _parity(actor)
    tricks_own = int(state.tricks[parity]) + int(state.tricks[parity + 2])
    if state.win is not None and _parity(state.win[0]) == parity:
        tricks_own += 1
    return max(0, int(state.contracts[parity]) - tricks_own)


def policy_a(state: State) -> int:
    """Level A: contract-blind lead, cheapest-winner follow and ruff, cheapest discard."""
    actor = state.actor
    hand = state.hands[actor]
    if not state.trick:
        suit = _longest_side(hand)
        return _lowest_of(hand, 3 if suit is None else suit)

    led = state.trick[0][1]
    if int(hand[led]):
        mask = int(hand[led])
        win = state.win
        opponent_wins = _parity(win[0]) != _parity(actor)
        if opponent_wins:
            winning = 0
            for r in range(13):
                if mask >> r & 1 and _beats(led, r, win):
                    winning |= 1 << r
            if winning:
                return led * 13 + _low_rank(winning)
        return led * 13 + _low_rank(mask)
    # Void: the "cheapest winning card" check comes before the discard clause,
    # so a void seat ruffs with its cheapest winning spade when an opponent is
    # winning, and otherwise discards its cheapest card (SPEC 3.2 follow ladder).
    win = state.win
    if _parity(win[0]) != _parity(actor):
        spades = int(hand[3])
        winning = 0
        for r in range(13):
            if spades >> r & 1 and _beats(3, r, win):
                winning |= 1 << r
        if winning:
            return 3 * 13 + _low_rank(winning)
    return _cheapest(hand)


def policy_b(state: State) -> int:
    """Level B: contract-aware lead/follow ladder (SPEC 3.2)."""
    actor = state.actor
    hand = state.hands[actor]
    need = _need(state, actor)
    if not state.trick:
        side = _shortest_side(hand) if need == 0 else None
        if side is not None:
            return _lowest_of(hand, side)
        if not (int(hand[0]) or int(hand[1]) or int(hand[2])):
            return _lowest_of(hand, 3)
        if state.broken:
            best = None
            for suit in range(4):
                mask = int(hand[suit])
                if not mask:
                    continue
                key = (_high_rank(mask), suit)
                if best is None or key > best[0]:
                    best = (key, suit)
            return best[1] * 13 + _high_rank(int(hand[best[1]]))
        return _lowest_of(hand, _longest_side(hand))

    led = state.trick[0][1]
    has_led = bool(int(hand[led]))
    partner_wins = _parity(state.win[0]) == _parity(actor)
    if partner_wins:
        return _lowest_of(hand, led) if has_led else _cheapest(hand)

    if not has_led:
        if need >= 1:
            spades = int(hand[3])
            if spades:
                winning = 0
                for r in range(13):
                    if spades >> r & 1 and _beats(3, r, state.win):
                        winning |= 1 << r
                if winning:
                    return 3 * 13 + _low_rank(winning)
        # Fall through to the need/void branches with no led-suit option.
        if need == 0:
            nonwinner = 0
            for suit in range(3):
                nonwinner |= int(hand[suit])
            if state.win[1] == 3:
                nonwinner |= int(hand[3]) & ((1 << state.win[2]) - 1)
            if nonwinner:
                return _cheapest(_masks_from_union(hand, nonwinner))
            return _cheapest(hand)
        side = _shortest_side(hand)
        return _lowest_of(hand, 3 if side is None else side)

    if need >= 1:
        mask = int(hand[led])
        winning = 0
        for r in range(13):
            if mask >> r & 1 and _beats(led, r, state.win):
                winning |= 1 << r
        if winning:
            return led * 13 + _low_rank(winning)
        return led * 13 + _low_rank(mask)

    # need == 0 and following: cheapest non-winner; if every card wins, cheapest.
    mask = int(hand[led])
    if state.win[1] == led:
        nonwinner = mask & ((1 << state.win[2]) - 1)
    else:
        nonwinner = mask
    if nonwinner:
        return led * 13 + _low_rank(nonwinner)
    return led * 13 + _low_rank(mask)


def _masks_from_union(hand, union_mask: int) -> list[int]:
    """Keep only cards whose rank bit is in ``union_mask``, per real suit.

    Card ids share the same rank bit across suits, so the caller must AND the
    rank filter with each suit's own mask; treating ``union_mask`` as a single
    pseudo-suit would invent cards the seat does not hold.
    """
    return [int(hand[suit]) & union_mask for suit in range(4)]


def play_scalar(hands, leader=0, level="A", contracts=None) -> list[int]:
    """Play one deal; return the four trick counts (N, E, S, W)."""
    if level not in ("A", "B"):
        raise ValueError(f"play_scalar supports A and B, got {level!r}")
    state = State(hands, leader, (0, 0) if contracts is None else contracts)
    while sum(state.tricks) < 13:
        if level == "A":
            card = policy_a(state)
        else:
            card = policy_b(state)
        state.play(card)
    return [int(t) for t in state.tricks]


# ---------------------------------------------------------------------------
# Vectorised engine
# ---------------------------------------------------------------------------


def _cheapest_vec(masks: np.ndarray):
    k = masks.shape[0]
    rows = np.arange(k)
    ranks = LOW[masks].astype(np.int16)
    score = ranks * 4 + np.arange(4, dtype=np.int16)
    suit = np.argmin(score, axis=1)
    rank = LOW[masks[rows, suit]]
    return suit, rank


def _highest_vec(masks: np.ndarray):
    k = masks.shape[0]
    rows = np.arange(k)
    ranks = HIGH[masks].astype(np.int16)
    score = ranks * 4 + np.arange(4, dtype=np.int16)
    suit = np.argmax(score, axis=1)
    rank = HIGH[masks[rows, suit]]
    return suit, rank


def _shortest_side_vec(masks: np.ndarray):
    lens = POP[masks[:, :3]].astype(np.int16)
    key = np.where(lens > 0, lens * 4 + np.arange(3, dtype=np.int16), 999)
    return np.argmin(key, axis=1)


def _longest_side_vec(masks: np.ndarray):
    lens = POP[masks[:, :3]].astype(np.int16)
    return np.argmax(lens, axis=1)


def _policy_a_vec(hand, actor, j, led, win_actor, win_suit, win_rank):
    k = hand.shape[0]
    rows = np.arange(k)
    if j == 0:
        lens = POP[hand[:, :3]].astype(np.int16)
        has_side = lens.max(axis=1) > 0
        suit = np.where(has_side, np.argmax(lens, axis=1), 3)
        rank = LOW[hand[rows, suit]]
        return suit.astype(np.int64), rank.astype(np.int64)

    lm = hand[rows, led]
    has = lm != 0
    opponent = (win_actor % 2) != (actor % 2)
    beat = np.zeros(k, dtype=np.uint16)
    same = led == win_suit
    if same.any():
        idx = np.nonzero(same)[0]
        beat[idx] = GT[win_rank[idx], lm[idx]]
    choose_beat = has & opponent & (beat != 0)
    rank_follow = LOW[lm]
    rank_beat = LOW[beat]
    cheap_suit, cheap_rank = _cheapest_vec(hand)
    # Void and an opponent is winning: the winning-card check precedes the
    # discard clause, so the cheapest winning spade is a legal "card that wins".
    spades = hand[:, 3]
    sp_beat = np.zeros(k, dtype=np.uint16)
    if (win_suit != 3).any():
        idx = np.nonzero(win_suit != 3)[0]
        sp_beat[idx] = spades[idx]
    idx = np.nonzero(win_suit == 3)[0]
    if idx.size:
        sp_beat[idx] = GT[win_rank[idx], spades[idx]]
    void_ruff = (~has) & opponent & (sp_beat != 0)
    suit = np.where(void_ruff, 3, np.where(has, led, cheap_suit))
    rank = np.where(void_ruff, LOW[sp_beat], np.where(has, np.where(choose_beat, rank_beat, rank_follow), cheap_rank))
    return suit.astype(np.int64), rank.astype(np.int64)


def _policy_b_vec(hand, actor, j, led, win_actor, win_suit, win_rank, contracts, tricks, broken):
    k = hand.shape[0]
    rows = np.arange(k)
    parity = actor % 2
    c_own = contracts[rows, parity].astype(np.int64)
    partner = 1 - parity
    if j == 0:
        partner_wins = np.zeros(k, dtype=bool)
        tricks_own = tricks[rows, parity] + tricks[rows, parity + 2]
    else:
        partner_wins = ((win_actor % 2) == parity)
        tricks_own = tricks[rows, parity] + tricks[rows, parity + 2] + partner_wins.astype(np.int64)
    need = np.maximum(0, c_own - tricks_own)

    cheap_suit, cheap_rank = _cheapest_vec(hand)
    if j == 0:
        lens = POP[hand[:, :3]].astype(np.int16)
        has_side = lens.max(axis=1) > 0
        short_suit = _shortest_side_vec(hand)
        long_suit = _longest_side_vec(hand)

        # b1: need 0 -> lowest of shortest side suit.
        b1_suit = short_suit
        b1_rank = LOW[hand[rows, b1_suit]]
        # b2: no side suit -> lowest spade.
        b2_suit = np.full(k, 3)
        b2_rank = LOW[hand[:, 3]]
        # b3: need > 0, side exists, broken -> highest card.
        b3_suit, b3_rank = _highest_vec(hand)
        # b4: need > 0, side exists, not broken -> lowest of longest side suit.
        b4_suit = long_suit
        b4_rank = LOW[hand[rows, b4_suit]]

        cond1 = has_side & (need == 0)
        cond2 = ~has_side
        cond3 = has_side & (need > 0) & broken
        cond4 = has_side & (need > 0) & ~broken

        suit = np.where(cond1, b1_suit, np.where(cond2, b2_suit, np.where(cond3, b3_suit, b4_suit)))
        rank = np.where(cond1, b1_rank, np.where(cond2, b2_rank, np.where(cond3, b3_rank, b4_rank)))
        return suit.astype(np.int64), rank.astype(np.int64)

    lm = hand[rows, led]
    has = lm != 0
    opponent = ~partner_wins

    # b1: partner winning -> cheapest legal.
    b1_suit = np.where(has, led, cheap_suit)
    b1_rank = np.where(has, LOW[lm], cheap_rank)

    # b2: void, opponent winning, need>=1, a spade beats the current winner.
    spades = hand[:, 3]
    sp_beat = np.zeros(k, dtype=np.uint16)
    if (win_suit != 3).any():
        idx = np.nonzero(win_suit != 3)[0]
        sp_beat[idx] = spades[idx]
    idx = np.nonzero(win_suit == 3)[0]
    if idx.size:
        sp_beat[idx] = GT[win_rank[idx], spades[idx]]
    cond2 = (~has) & opponent & (need >= 1) & (sp_beat != 0)
    b2_suit = np.full(k, 3)
    b2_rank = LOW[sp_beat]

    # b3: following, opponent winning, need>=1, a led-suit card wins.
    beat = np.zeros(k, dtype=np.uint16)
    same = led == win_suit
    if same.any():
        idx = np.nonzero(same)[0]
        beat[idx] = GT[win_rank[idx], lm[idx]]
    cond3 = opponent & (need >= 1) & has & (beat != 0)
    b3_suit = led
    b3_rank = LOW[beat]

    # b4: opponent winning, need == 0 -> cheapest non-winner.
    nw = np.zeros_like(hand)
    follow_nw = lm.copy()
    if (win_suit == led).any():
        idx = np.nonzero(win_suit == led)[0]
        follow_nw[idx] = lm[idx] & ((1 << win_rank[idx]) - 1)
    for suit in range(3):
        nw[:, suit] = hand[:, suit]
    if (win_suit == 3).any():
        idx = np.nonzero(win_suit == 3)[0]
        nw[idx, 3] = hand[idx, 3] & ((1 << win_rank[idx]) - 1)
    legal_nw = np.where(has[:, None], np.zeros_like(hand), nw)
    legal_nw[rows[has], led[has]] = follow_nw[has]
    b4_suit, b4_rank = _cheapest_vec(legal_nw)
    # if every legal card wins, fall back to the cheapest legal card
    empty4 = legal_nw.sum(axis=1) == 0
    if empty4.any():
        b4_suit = np.where(empty4, b1_suit, b4_suit)
        b4_rank = np.where(empty4, b1_rank, b4_rank)
    cond4 = opponent & (need == 0)

    # b5: fallback.
    side = _shortest_side_vec(hand)
    b5_suit = np.where(has, led, np.where(side >= 0, side, 3))
    # _shortest_side_vec returns 0 when no side suit exists; fix with has_side
    has_side5 = POP[hand[:, :3]].max(axis=1) > 0
    b5_suit = np.where(has, led, np.where(has_side5, side, 3))
    b5_rank = np.where(has, LOW[lm], np.where(has_side5, LOW[hand[rows, b5_suit]], LOW[hand[:, 3]]))

    suit = np.where(cond4, b4_suit, b5_suit)
    rank = np.where(cond4, b4_rank, b5_rank)
    suit = np.where(cond3, b3_suit, suit)
    rank = np.where(cond3, b3_rank, rank)
    suit = np.where(cond2, b2_suit, suit)
    rank = np.where(cond2, b2_rank, rank)
    suit = np.where(partner_wins, b1_suit, suit)
    rank = np.where(partner_wins, b1_rank, rank)
    return suit.astype(np.int64), rank.astype(np.int64)


def play_batch(hands, leader, level="A", contracts=None) -> np.ndarray:
    """Play K deals in lockstep; return ``(K, 4)`` trick counts.

    ``hands`` is ``(K, 4, 4)`` uint16 suit masks, ``leader`` is ``(K,)``.
    ``contracts`` is ``(K, 2)`` (NS, EW) or ``(2,)``; only level B reads it.
    """
    hands = np.array(hands, dtype=np.uint16, copy=True)
    if hands.ndim != 3 or hands.shape[1:] != (4, 4):
        raise ValueError("hands must be (K, 4, 4)")
    k = hands.shape[0]
    leader = np.asarray(leader, dtype=np.int64).reshape(-1)
    if leader.shape[0] == 1 and k > 1:
        leader = np.repeat(leader, k)
    if leader.shape[0] != k:
        raise ValueError("leader must have K entries")
    if level not in ("A", "B"):
        raise ValueError(f"play_batch supports A and B, got {level!r}")
    if contracts is None:
        contracts_arr = np.zeros((k, 2), dtype=np.int64)
    else:
        contracts_arr = np.asarray(contracts, dtype=np.int64)
        if contracts_arr.ndim == 1:
            contracts_arr = np.tile(contracts_arr, (k, 1))
    tricks = np.zeros((k, 4), dtype=np.int64)
    broken = np.zeros(k, dtype=bool)
    rows = np.arange(k)
    win_actor = np.zeros(k, dtype=np.int64)
    win_suit = np.zeros(k, dtype=np.int64)
    win_rank = np.zeros(k, dtype=np.int64)

    for t in range(13):
        led = np.zeros(k, dtype=np.int64)
        for j in range(4):
            actor = (leader + j) % 4
            hand = hands[rows, actor]
            if level == "A":
                suit, rank = _policy_a_vec(hand, actor, j, led, win_actor, win_suit, win_rank)
            else:
                suit, rank = _policy_b_vec(
                    hand, actor, j, led, win_actor, win_suit, win_rank,
                    contracts_arr, tricks, broken,
                )
            if j == 0:
                led = suit.copy()
            # Place the card.
            bits = (np.uint16(1) << rank.astype(np.uint16))
            hands[rows, actor, suit] = hands[rows, actor, suit] & ~bits
            broken |= suit == 3
            if j == 0:
                win_actor = actor.copy()
                win_suit = suit.copy()
                win_rank = rank.copy()
            else:
                beats = ((suit == win_suit) & (rank > win_rank)) | ((suit == 3) & (win_suit != 3))
                win_actor = np.where(beats, actor, win_actor)
                win_suit = np.where(beats, suit, win_suit)
                win_rank = np.where(beats, rank, win_rank)
        tricks[rows, win_actor] += 1
        leader = win_actor.copy()
    return tricks
