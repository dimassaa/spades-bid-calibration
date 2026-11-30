from __future__ import annotations

import inspect

import numpy as np

from spadescal.bidding import (
    apply_bias,
    bids_from_records,
    mc_tricks,
    nil_decisions,
    nil_gap,
    policy_bid,
    split_half_agreement,
)
from spadescal.cards import hand_masks


def random_hand_masks(rng, n=1):
    out = np.zeros((n, 4, 4), dtype=np.uint16)
    for i in range(n):
        deck = rng.permutation(52)
        out[i] = hand_masks([deck[0:13], deck[13:26], deck[26:39], deck[39:52]])
    return out


def test_mc_se_grows_as_inv_sqrt_K():
    rng = np.random.default_rng(7)
    hand = random_hand_masks(rng)[0]
    reps = 25
    means_small, means_big = [], []
    for r in range(reps):
        means_small.append(mc_tricks(hand, 256, np.random.default_rng(1000 + r), 0).mean())
        means_big.append(mc_tricks(hand, 1024, np.random.default_rng(2000 + r), 0).mean())
    se_small = float(np.std(means_small, ddof=1))
    se_big = float(np.std(means_big, ddof=1))
    ratio = se_small / se_big
    assert 1.5 < ratio < 3.0


def test_mc_deterministic_given_seed():
    rng = np.random.default_rng(3)
    hand = random_hand_masks(rng)[0]
    a = mc_tricks(hand, 128, np.random.default_rng(20261129), 1)
    b = mc_tricks(hand, 128, np.random.default_rng(20261129), 1)
    assert np.array_equal(a, b)


def test_bias_shifts_contract_by_b_absent_clamp():
    bids = [5, 3, 6, 2]
    assert apply_bias(bids, 1)["delta_contract"] == 2
    assert apply_bias(bids, -2)["delta_contract"] == -4
    # One nil: only South shifts, so the contract moves by b, not 2b.
    nil_bids = [0, 3, 6, 2]
    assert apply_bias(nil_bids, 2)["bids"] == [0, 3, 8, 2]
    assert apply_bias(nil_bids, 2)["delta_contract"] == 2


def test_bias_applies_to_each_numeric_partner():
    out = apply_bias([5, 3, 6, 2], 1)
    assert out["bids"] == [6, 3, 7, 2]


def test_bias_clamps_at_1_and_13():
    low = apply_bias([1, 3, 13, 2], -1)
    assert low["bids"] == [1, 3, 12, 2]
    assert low["delta_contract"] == -1
    high = apply_bias([1, 3, 13, 2], 1)
    assert high["bids"] == [2, 3, 13, 2]
    assert high["delta_contract"] == 1


def test_nil_decision_follows_ev_comparison():
    k = 500
    self_zero = np.zeros(k, dtype=int)
    partner_high = np.full(k, 8, dtype=int)
    gap_nil = nil_gap(self_zero, partner_high)
    assert gap_nil["gap"] > 0
    self_five = np.full(k, 5, dtype=int)
    partner_five = np.full(k, 5, dtype=int)
    gap_num = nil_gap(self_five, partner_five)
    assert gap_num["gap"] < 0


def test_nil_decision_invariant_across_bias():
    bids = [0, 3, 6, 2]
    for b in (-2, -1, 0, 1, 2):
        out = apply_bias(bids, b)
        assert out["bids"][0] == 0
        assert out["bids"][1] == 3 and out["bids"][3] == 2


def _synthetic_samples(rng, k=32):
    tricks = np.zeros((4, k, 4), dtype=int)
    for seat in range(4):
        tricks[seat, :, seat] = rng.integers(0, 7, size=k)
    # Fill partners/opponents consistently enough for the nil rule.
    for seat in range(4):
        tricks[seat, :, (seat + 2) % 4] = rng.integers(0, 9, size=k)
    return tricks


def test_nil_at_most_one_per_partnership():
    rng = np.random.default_rng(17)
    checked = 0
    for _ in range(4000):
        tricks = _synthetic_samples(rng, k=16)
        decision = nil_decisions(tricks)
        nil = decision["nil_seats"]
        assert not ({0, 2} <= nil)
        assert not ({1, 3} <= nil)
        checked += 1
    assert checked == 4000


def test_nil_end_to_end_small():
    rng = np.random.default_rng(18)
    hands = random_hand_masks(rng, n=20)
    for hand in hands:
        tricks = {seat: mc_tricks(hand[seat], 64, np.random.default_rng(seat), seat) for seat in range(4)}
        # Rebuild the (K,4) matrices the experiment uses.
        samples = np.stack([tricks[s] for s in range(4)], axis=1)
        all_samples = np.stack([samples for _ in range(4)], axis=0)
        decision = nil_decisions(all_samples)
        assert not ({0, 2} <= decision["nil_seats"])
        assert not ({1, 3} <= decision["nil_seats"])


def test_nil_arbitration_deterministic():
    k = 200
    zero = np.zeros(k, dtype=int)
    samples = np.zeros((4, k, 4), dtype=int)
    samples[0, :, 0] = zero
    samples[0, :, 2] = 8
    samples[2, :, 2] = zero
    samples[2, :, 0] = 5
    out = nil_decisions(samples)
    assert out["nil_seats"] == {0, 1}
    assert out["seats"][0]["gap"] > out["seats"][2]["gap"]
    bids = bids_from_records(out["seats"])
    assert bids[0] == 0
    assert 1 <= bids[2] <= 13


def test_nil_arbitration_tie_picks_lower_seat():
    k = 200
    samples = np.zeros((4, k, 4), dtype=int)
    # Seats 0 and 2 see mirror-image samples, so both prefer nil with exactly
    # the same gap. The frozen rule then picks the lower seat index (0).
    samples[0, :, 2] = 5
    samples[2, :, 0] = 5
    out = nil_decisions(samples)
    assert out["seats"][0]["gap"] == out["seats"][2]["gap"]
    assert 0 in out["nil_seats"]
    assert 2 not in out["nil_seats"]


def test_partner_bid_uses_only_own_hand():
    params = list(inspect.signature(policy_bid).parameters)
    assert params == ["hand", "K", "rng", "seat"]
    rng = np.random.default_rng(5)
    hand = random_hand_masks(rng)[0]
    a = policy_bid(hand, 128, np.random.default_rng(9), 0)
    b = policy_bid(hand, 128, np.random.default_rng(9), 0)
    assert a == b


def test_split_half_agreement_counts_player_deals():
    rng = np.random.default_rng(23)
    samples = np.zeros((4, 32, 4), dtype=int)
    for seat in range(4):
        samples[seat, :, seat] = rng.integers(0, 6, size=32)
    out = split_half_agreement(samples)
    assert 0 <= out["agree"] <= 4
