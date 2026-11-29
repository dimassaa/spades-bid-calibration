from __future__ import annotations

import numpy as np
import pytest

from spadescal.cards import hand_masks, parse_card
from spadescal.play import State, legal_moves, play_batch, play_scalar, policy_a, policy_b
from spadescal.scoring import score_deal


def parse_hand(text: str) -> list[int]:
    return [parse_card(token) for token in text.split()]


DEAL_A = [
    parse_hand("S5 S3 S2 H5 DA D5 D4 D3 D2 CK C7 C3 C2"),
    parse_hand("SA SQ S9 S6 HA HQ HT H7 DT D8 CA CQ CJ"),
    parse_hand("SK SJ S8 HJ H8 H6 H3 DK DQ DJ D6 CT C9"),
    parse_hand("ST S7 S4 HK H9 H4 H2 D9 D7 C8 C6 C5 C4"),
]
DEAL_B = [
    parse_hand("SA SQ S9 S7 S5 HA H2 DJ D4 CT C7 C6 C4"),
    parse_hand("SK S6 S3 HQ HT DQ D7 D5 D3 CK CQ C8 C3"),
    parse_hand("SJ S8 S2 H9 H6 H5 H4 H3 DA D9 D2 C5 C2"),
    parse_hand("ST S4 HK HJ H8 H7 DK DT D8 D6 CA CJ C9"),
]
DEAL_C = [
    parse_hand("HQ HJ HT H9 H7 D8 D7 D6 D4 C8 C7 C4 C3"),
    parse_hand("SQ SJ S7 S5 S4 H6 H2 DQ DT D9 CQ CJ C9"),
    parse_hand("SA SK ST S9 S2 HA H8 H5 DK D5 D3 CK CT"),
    parse_hand("S8 S6 S3 HK H4 H3 DA DJ D2 CA C6 C5 C2"),
]


def random_deals(k: int, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    out = np.zeros((k, 4, 4), dtype=np.uint16)
    for i in range(k):
        deck = rng.permutation(52)
        hands = [deck[0:13], deck[13:26], deck[26:39], deck[39:52]]
        out[i] = hand_masks(hands)
    return out


def test_play_scalar_matches_vectorised_random_200():
    hands = random_deals(200, seed=11)
    rng = np.random.default_rng(12)
    leaders = rng.integers(0, 4, size=200)
    contracts = np.stack([rng.integers(0, 14, size=200), rng.integers(0, 14, size=200)], axis=1)
    for level in ("A", "B"):
        batch = play_batch(hands, leaders, level=level, contracts=contracts)
        for i in range(hands.shape[0]):
            scalar = play_scalar(hands[i], int(leaders[i]), level=level, contracts=contracts[i])
            assert scalar == list(batch[i]), (level, i, scalar, list(batch[i]))


def test_play_tricks_conserve():
    hands = random_deals(2000, seed=21)
    leaders = np.zeros(2000, dtype=int)
    batch = play_batch(hands, leaders, level="A")
    assert np.all(batch.sum(axis=1) == 13)
    assert np.all(batch >= 0)
    for i in range(20):
        assert sum(play_scalar(hands[i], 0, level="B", contracts=(4, 6))) == 13


def test_play_legality_follow_suit():
    hands = random_deals(50, seed=31)
    for i in range(50):
        state = State(hands[i], leader=int(i % 4))
        for _ in range(52):
            actor = state.actor
            legal = legal_moves(state)
            assert legal
            hand = state.hands[actor]
            if state.trick:
                led = state.trick[0][1]
                if hand[led]:
                    assert all(c // 13 == led for c in legal)
                else:
                    assert len(legal) == int(np.sum([bin(int(m)).count("1") for m in hand]))
            else:
                side = any(int(hand[s]) for s in range(3))
                if side and not state.broken:
                    assert all(c // 13 != 3 for c in legal)
            state.play(policy_a(state))


def test_play_spades_not_led_before_break():
    hands = random_deals(40, seed=41)
    checked = 0
    for i in range(40):
        state = State(hands[i], leader=0)
        while sum(state.tricks) < 13:
            actor = state.actor
            hand = state.hands[actor]
            if not state.trick and not state.broken and any(int(hand[s]) for s in range(3)):
                card = policy_a(state)
                assert card // 13 != 3
                checked += 1
            state.play(policy_a(state))
    assert checked > 0


def test_play_all_spade_hand_may_lead_spade():
    # North holds only spades; leading one must be legal and chosen.
    hands = np.zeros((4, 4), dtype=np.uint16)
    hands[0, 3] = np.uint16(0x1FFF)
    hands[1, 0] = np.uint16(0x1FFF)
    hands[2, 1] = np.uint16(0x1FFF)
    hands[3, 2] = np.uint16(0x1FFF)
    state = State(hands, leader=0)
    legal = legal_moves(state)
    assert legal and all(c // 13 == 3 for c in legal)
    assert policy_a(state) // 13 == 3


def test_play_level_a_ignores_contract():
    hands = random_deals(10, seed=51)
    one = play_batch(hands, np.zeros(10, dtype=int), level="A", contracts=np.tile([2, 12], (10, 1)))
    two = play_batch(hands, np.zeros(10, dtype=int), level="A", contracts=np.tile([9, 1], (10, 1)))
    assert np.array_equal(one, two)


def test_level_b_ruffs_when_void_and_need_positive():
    # Trick: N leads H5, E wins with HK, S is void and holds S3 plus side cards.
    hands = np.zeros((4, 4), dtype=np.uint16)
    hands[0, 2] = 1 << 3  # N: H5
    hands[1, 2] = 1 << 11  # E: HK
    hands[2, 2] = 0
    hands[2, 3] = 1 << 1  # S: S3
    hands[2, 0] = 1 << 0 | 1 << 1  # S: C2, C3
    hands[3, 0] = 1 << 2  # W: C4 (unused before S decides)
    state = State(hands, leader=0, contracts=(3, 0))
    state.play(parse_card("H5"))
    state.play(parse_card("HK"))
    assert state.actor == 2
    card = policy_b(state)
    assert card == parse_card("S3")


def _assert_tricks(deal, expected, bids=None):
    masks = hand_masks(deal)
    got = play_scalar(masks, leader=0, level="A")
    assert got == expected


def test_play_fixture_deal_a():
    _assert_tricks(DEAL_A, [4, 5, 4, 0])


def test_play_fixture_deal_b():
    _assert_tricks(DEAL_B, [4, 4, 2, 3])


def test_play_fixture_deal_c():
    _assert_tricks(DEAL_C, [1, 2, 7, 3])


def _assert_score(deal, bids, nil, g0_ns, g0_ew, tricks, expected_ns, expected_ew):
    masks = hand_masks(deal)
    got = play_scalar(masks, leader=0, level="A")
    assert got == tricks
    out = score_deal(bids, got, nil, {"NS": g0_ns, "EW": g0_ew})
    assert out["NS"]["net"] == expected_ns
    assert out["EW"]["net"] == expected_ew


def test_score_fixture_deal_a():
    _assert_score(DEAL_A, (2, 6, 3, 2), (), 6, 0, [4, 5, 4, 0], 53, -80)


def test_score_fixture_deal_b():
    _assert_score(DEAL_B, (5, 3, 2, 2), (), 0, 0, [4, 4, 2, 3], -70, 52)


def test_score_fixture_deal_c():
    _assert_score(DEAL_C, (0, 4, 6, 2), (0,), 9, 0, [1, 2, 7, 3], -139, -60)


@pytest.mark.parametrize("level", ["A", "B"])
def test_play_batch_vectorised_fixtures(level):
    masks = hand_masks(DEAL_C)
    batch = play_batch(masks[None], [0], level=level, contracts=np.array([[6, 6]]))
    assert list(batch[0]) == play_scalar(masks, 0, level=level, contracts=(6, 6))
