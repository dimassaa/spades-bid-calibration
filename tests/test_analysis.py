from __future__ import annotations

import itertools

import numpy as np
import pytest

from spadescal.analysis import (
    closed_form,
    holm,
    mcnemar_exact,
    mechanical_cost_table,
    paired_bootstrap,
    wilson,
)
from spadescal.cards import hand_masks, parse_card
from spadescal.play import play_scalar
from spadescal.scoring import contract_score, score_deal
from spadescal.variance import (
    TERMS,
    bid_share_two_paths,
    shapley_from_eta,
    variance_partition,
    variance_partition_ordered,
)


def test_mechanical_cost_matches_closed_form():
    for c in range(1, 14):
        for m in range(-6, 7):
            T = c + m
            if not 0 <= T <= 13:
                continue
            table = closed_form(c, m)
            for shift, key in ((1, "d1_plus"), (-1, "d1_minus"), (2, "d2_plus"), (-2, "d2_minus")):
                if c + shift < 1:
                    assert table[key] is None
                    continue
                expected = contract_score(c + shift, T) - contract_score(c, T)
                assert table[key] == expected, (c, m, key)


def test_mechanical_cost_bag_threshold():
    # c=8, T=9, g0=9: the overtrick crosses ten bags, so the base score is
    # 81-100=-19 and the two-step overbid scores -100: delta -81, not -181.
    out = mechanical_cost_table(np.array([9]), np.array([8]), np.array([9]))
    assert out[8]["e_d2_plus"] == -81
    # c=8, T=10, g0=9: two overtricks cross the threshold once; delta +118.
    out = mechanical_cost_table(np.array([10]), np.array([8]), np.array([9]))
    assert out[8]["e_d2_plus"] == 118


def _fixture_bid_arms(c: int, seed: int, one_nil: bool):
    rng = np.random.default_rng(seed)
    deck = rng.permutation(52)
    hands = hand_masks([deck[0:13], deck[13:26], deck[26:39], deck[39:52]])
    tricks = play_scalar(hands, 0, level="A")
    if one_nil:
        bids = [0, 3, c, 2]
        nil = (0,)
    else:
        low = c // 2
        bids = [low, 3, c - low, 2]
        nil = ()
    g0 = {"NS": int(rng.integers(0, 10)), "EW": 0}
    return hands, bids, tricks, nil, g0


@pytest.mark.parametrize("c", [3, 5, 7, 9, 11])
def test_closed_form_matches_simulator(c):
    checked = 0
    for seed in range(40):
        for one_nil in (False, True):
            hands, bids, tricks, nil, g0 = _fixture_bid_arms(c, seed, one_nil)
            base = score_deal(bids, tricks, nil, g0)["NS"]["net"]
            c0 = sum(bids[s] for s in (0, 2) if s not in nil)
            t_ns = sum(tricks[s] for s in (0, 2) if s not in nil)
            m = t_ns - c0
            for shift, key, dc in ((1, "d1_plus", 1), (-1, "d1_minus", -1), (2, "d2_plus", 2), (-2, "d2_minus", -2)):
                if one_nil and abs(dc) != 1:
                    continue
                if not one_nil and abs(dc) != 2:
                    continue
                if c0 + dc < 1:
                    continue
                shifted = list(bids)
                if one_nil:
                    shifted[2] = int(np.clip(shifted[2] + dc, 1, 13))
                else:
                    shifted[0] = int(np.clip(shifted[0] + dc // 2, 1, 13))
                    shifted[2] = int(np.clip(shifted[2] + dc // 2, 1, 13))
                # Skip clamped arms: the realised delta is not the nominal one.
                realised = sum(shifted[s] for s in (0, 2) if s not in nil) - c0
                if realised != dc:
                    continue
                arm = score_deal(shifted, tricks, nil, g0)["NS"]["net"]
                table = closed_form(c0, m)[key]
                assert table is not None
                nil_bags = sum(tricks[s] for s in nil)
                base_total = g0["NS"] + max(0, t_ns - c0) + nil_bags
                shift_total = g0["NS"] + max(0, t_ns - (c0 + dc)) + nil_bags
                expected = table + 100 * (base_total // 10 - shift_total // 10)
                assert arm - base == expected, (c, seed, one_nil, key, arm - base, expected)
                checked += 1
    assert checked > 0


def test_variance_partition_has_nine_terms():
    rng = np.random.default_rng(0)
    Y = rng.normal(size=(12, 5, 3, 4))
    part = variance_partition(Y)
    assert tuple(part) == TERMS
    assert len(part) == 9


def test_variance_partition_sums_to_one():
    rng = np.random.default_rng(1)
    Y = rng.normal(size=(20, 5, 3, 4)) + rng.normal(size=(20, 1, 1, 1))
    part = variance_partition(Y)
    total = sum(v["eta2"] for v in part.values())
    assert abs(total - 1.0) < 1e-12
    assert abs(sum(v["ss"] for v in part.values()) - np.sum((Y - Y.mean()) ** 2)) < 1e-8
    assert part["deal"]["df"] == 19
    assert part["rotation"]["df"] == 3


def test_eta2_order_invariant():
    rng = np.random.default_rng(2)
    Y = (
        rng.normal(size=(10, 5, 3, 4))
        + rng.normal(size=(10, 5, 1, 1))
        + 0.5 * rng.normal(size=(1, 5, 3, 1))
    )
    base = variance_partition(Y)
    permuted = variance_partition_ordered(np.transpose(Y, (0, 2, 1, 3)), ("deal", "play", "bias", "rotation"))
    for term in TERMS:
        assert abs(base[term]["eta2"] - permuted[term]["eta2"]) < 1e-12, term


def test_eta2_matches_two_aggregation_paths():
    rng = np.random.default_rng(3)
    Y = rng.normal(size=(15, 5, 3, 4)) + rng.normal(size=(15, 5, 3, 1))
    paths = bid_share_two_paths(Y)
    assert abs(paths["ss_bias"] - paths["ss_bias_collapsed"]) < 1e-9
    assert abs(paths["ss_total"] - paths["ss_total_twopass"]) < 1e-9
    part = variance_partition(Y)
    assert abs(part["bias"]["eta2"] - paths["ss_bias_collapsed"] / paths["ss_total_twopass"]) < 1e-12


def test_shapley_closed_form_nonzero_interaction():
    eta = {
        "deal": 0.30,
        "bias": 0.10,
        "play": 0.06,
        "deal×bias": 0.20,
        "deal×play": 0.08,
        "bias×play": 0.04,
        "bias×play×deal": 0.22,
    }
    phi = shapley_from_eta(eta)
    expected = eta["deal"] + 0.5 * (eta["deal×bias"] + eta["deal×play"]) + eta["bias×play×deal"] / 3
    assert abs(phi["deal"] - expected) < 1e-12
    assert abs(phi["deal"] - eta["deal"]) > 0.01


def test_bootstrap_recovers_known_mean():
    rng = np.random.default_rng(20261129)
    covered = 0
    for _ in range(100):
        sample = rng.exponential(1.0, size=500)
        boot = paired_bootstrap(sample, 500, rng)
        lo, hi = np.percentile(boot, [2.5, 97.5])
        covered += int(lo <= 1.0 <= hi)
    assert 90 <= covered <= 99


def test_holm_known_example():
    adjusted = holm([0.01, 0.02, 0.03, 0.04])
    assert np.allclose(adjusted, [0.04, 0.06, 0.06, 0.06])


def test_wilson_known_values():
    lo, hi = wilson(0, 10)
    assert abs(lo - 0.0) < 1e-9
    assert abs(hi - 0.2775) < 0.001
    lo, hi = wilson(5, 10)
    assert abs(lo - 0.2366) < 0.002
    assert abs(hi - 0.7634) < 0.002


def test_mcnemar_exact_known():
    assert abs(mcnemar_exact(10, 2) - 0.0386) < 0.0002
