from __future__ import annotations

import os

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
from spadescal.bidding import apply_bias
from spadescal.experiment import _deal, base_config
from spadescal.play import play_batch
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


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def test_forced_bid_arms_match_closed_form():
    """R5.5: validate the driver's arms, not a hand-shifted fixture.

    The committed board table stores the b=0 bids and contracts but not the
    per-arm trick vectors. Re-dealing from the frozen master seed and replaying
    level A reproduces the driver's arms exactly: level-A play is
    contract-blind, so T is identical across arms. ``apply_bias`` builds each
    arm, and both arm scores come from ``score_deal``, so the check is not
    tautological.
    """
    table_path = os.path.join(ROOT, "artifacts", "summaries", "board_cells.npz")
    z = np.load(table_path)
    config = base_config(smoke=False)
    n = len(z["contracts"])
    assert n == config["n_boards"]

    hands = np.array([_deal(config, i)[0] for i in range(n)])
    rotations = np.array(config["rotations"], dtype=np.int64)
    tricks = play_batch(
        np.repeat(hands, len(rotations), axis=0),
        np.tile(rotations, n),
        level="A",
    ).reshape(n, len(rotations), 4)

    levels = (3, 5, 7, 9, 11)
    checked = {c: 0 for c in levels}
    key_counts = {}
    excluded = 0
    for i in range(n):
        bids = [int(x) for x in z["bids"][i]]
        nil = {seat for seat, bid in enumerate(bids) if bid == 0}
        nil_ns = nil & {0, 2}
        g0 = int(z["g0"][i, 0])
        c0 = int(z["contracts"][i])
        assert c0 == sum(bids[s] for s in (0, 2) if bids[s] > 0)

        for bias in (1, -1):
            arm = apply_bias(bids, bias)
            realised = int(arm["delta_contract"])
            nominal = bias if nil_ns else 2 * bias
            # A clamp changes the treatment: one partner is already at 1 (or
            # 13), so the realised contract shift is not the arm's nominal one.
            if realised != nominal:
                excluded += 1
                continue
            key = {2: "d2_plus", -2: "d2_minus", 1: "d1_plus", -1: "d1_minus"}[realised]
            key_counts[(c0, key)] = key_counts.get((c0, key), 0) + 1
            for rotation in range(len(rotations)):
                deal_tricks = [int(x) for x in tricks[i, rotation]]
                t_ns = sum(deal_tricks[s] for s in (0, 2) if s not in nil)
                margin = t_ns - c0
                closed = closed_form(c0, margin)[key]
                assert closed is not None, (i, bias, c0, margin, key)

                nil_bags = sum(deal_tricks[s] for s in nil_ns)
                base_total = g0 + max(0, t_ns - c0) + nil_bags
                shift_total = g0 + max(0, t_ns - (c0 + realised)) + nil_bags
                expected = closed + 100 * (base_total // 10 - shift_total // 10)
                base = score_deal(bids, deal_tricks, nil, {"NS": g0, "EW": 0})["NS"]["net"]
                arm_score = score_deal(arm["bids"], deal_tricks, nil, {"NS": g0, "EW": 0})["NS"]["net"]
                assert arm_score - base == expected, (
                    i, bias, c0, margin, key, arm_score - base, expected
                )
        if c0 in checked:
            checked[c0] += 1

    for c in levels:
        assert checked[c] > 0, (c, checked)
        assert key_counts.get((c, "d2_plus"), 0) > 0, (c, key_counts)
    # The 699 clamped boards are the c=3..9 arms whose bid-1 seat cannot move
    # down. They are excluded above and pinned here so a silent arm change
    # cannot turn the clamp into a fake test case.
    assert excluded == 699, excluded
    # c=3 has no realised two-step underbid: 3 = 1+2, so the bid-1 seat clamps
    # and the contract falls by one. The c=3 e_d2_minus row is a counterfactual.
    assert key_counts.get((3, "d2_minus"), 0) == 0, key_counts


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
