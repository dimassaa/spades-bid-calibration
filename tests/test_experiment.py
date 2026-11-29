from __future__ import annotations

import csv
import json
import time

import pytest

import numpy as np

from spadescal.experiment import base_config, digest, result_hash, run, write_summaries


def tiny_config(workers=1, **overrides):
    config = base_config(smoke=True, workers=workers, out="unused")
    config.update(
        {
            "n_boards": 4,
            "K_bid": 32,
            "n_r4": 0,
            "n_r5": 0,
            "n_r6": 0,
            "bootstrap_B": 50,
        }
    )
    config.update(overrides)
    return config


def test_experiment_worker_count_invariance():
    one = run(tiny_config(workers=1))
    four = run(tiny_config(workers=4))
    assert result_hash(one) == result_hash(four)
    assert np.array_equal(one["cell_scores"], four["cell_scores"])


def test_experiment_board_independence():
    full = run(tiny_config())
    single = run(tiny_config(), board_indices=[2])
    for key in ("cell_scores", "cell_tricks", "cell_bags", "bids", "contracts"):
        assert np.array_equal(full[key][2], single[key][0]), key


def test_digest_changes_with_every_config_field():
    config = tiny_config()
    base = digest({k: v for k, v in config.items() if k not in ("workers", "out")})
    changes = {
        "mode": "full",
        "master_seed": config["master_seed"] + 1,
        "n_boards": config["n_boards"] + 1,
        "K_bid": config["K_bid"] * 2,
        "biases": [-2, 0, 2],
        "play_levels": ["A", "B"],
        "rotations": [0, 1],
        "variant_id": "OTHER",
        "nil_policy_id": "NEVER",
        "nil_threshold": 0.5,
        "bag_model": "zero",
        "n_r4": 1,
        "n_r5": 1,
        "n_r6": 1,
        "r6_K": 64,
        "bootstrap_B": 7,
    }
    for key, value in changes.items():
        changed = dict(config)
        changed[key] = value
        other = digest({k: v for k, v in changed.items() if k not in ("workers", "out")})
        assert other != base, key


def test_summaries_schema(tmp_path):
    result = run(tiny_config())
    manifest = write_summaries(result, str(tmp_path), "pytest")
    summaries = tmp_path / "summaries"
    with open(summaries / "cells.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))
    assert len(rows) == 15
    assert list(rows[0]) == [
        "bias",
        "play",
        "n_boards",
        "mean_points",
        "ci_lo",
        "ci_hi",
        "sd_points",
        "mean_bags",
        "bid_made_rate",
    ]
    with open(summaries / "deals_summary.json", encoding="utf-8") as fh:
        summary = json.load(fh)
    for key in ("n_boards", "master_seed", "K_bid", "wall_clock_s", "clamp_rate"):
        assert key in summary
    for key in (
        "master_seed",
        "n_boards",
        "K_bid",
        "biases",
        "play_levels",
        "rotations",
        "variant_id",
        "nil_policy_id",
        "nil_threshold",
        "bag_model",
        "split_half_disagreement",
        "python_version",
        "numpy_version",
        "code_sha256",
        "prereg_commit",
        "commands",
        "wall_clock_s",
        "measured_us_per_playout",
        "digest",
    ):
        assert key in manifest
    assert len(manifest["digest"]) == 64


@pytest.mark.slow
def test_smoke_under_180s():
    config = base_config(smoke=True, workers=1, out="unused")
    started = time.perf_counter()
    run(config)
    assert time.perf_counter() - started < 180.0
