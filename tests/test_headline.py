from __future__ import annotations

import csv
import json
import os

import pytest

from spadescal.experiment import base_config, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUMMARIES = os.path.join(ROOT, "artifacts", "summaries")


def _rows(name):
    with open(os.path.join(SUMMARIES, name), newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _manifest():
    with open(os.path.join(ROOT, "artifacts", "manifest.json"), encoding="utf-8") as fh:
        return json.load(fh)


def test_headline_cell_means_frozen():
    """Smoke cell means must match the values baked after the first accepted run.

    Catches any change to the play policies, deal RNG wiring, bid estimator,
    scoring rule, bag model or rotation handling: every one of those moves at
    least one of the 15 means. Tolerance 0.01 points, far below any real change.
    """
    with open(os.path.join(ROOT, "tests", "headline_smoke.json"), encoding="utf-8") as fh:
        baked = json.load(fh)
    result = run(base_config(smoke=True, workers=1, out="unused"))
    mean = result["cell_scores"].astype(float).mean(axis=(0, 3))
    biases = list(base_config(smoke=True)["biases"])
    levels = list(base_config(smoke=True)["play_levels"])
    for row in baked:
        bi = biases.index(row["bias"])
        pi = levels.index(row["play"])
        assert abs(mean[bi, pi] - row["mean_points"]) <= 0.01, (row["bias"], row["play"], mean[bi, pi])


def test_headline_committed_values():
    """Pin the published headline to the committed campaign summaries.

    This is the number a reader repeats, so it must fail if the campaign is
    re-run with a different seed/config, if a bias sign is flipped, if the
    bootstrap path changes, or if the variance partition is edited. Tolerances
    are explicit: 1e-6 points for means and contrasts, 1e-9 for shares, and
    exact equality for the design constants. It would catch a swap of the +1
    and -1 arms, a changed n or K_bid, and any silent re-computation of eta^2.
    """
    manifest = _manifest()
    assert manifest["n_boards"] == 4000
    assert manifest["K_bid"] == 8192
    assert manifest["master_seed"] == 20261129
    assert manifest["bootstrap_B"] == 10000
    assert manifest["variant_id"] == "PAGAT-BASIC-4P-2026"
    assert manifest["prereg_commit"] == "516632163ba94825d2bfc999b5e03cef4caa9023"

    cells = {(int(r["bias"]), r["play"]): r for r in _rows("cells.csv")}
    assert len(cells) == 15
    assert int(cells[(1, "B")]["n_boards"]) == 4000
    assert abs(float(cells[(1, "B")]["mean_points"]) - (-53.20525)) < 1e-6
    assert abs(float(cells[(0, "B")]["mean_points"]) - 28.109375) < 1e-6
    assert abs(float(cells[(-1, "B")]["mean_points"]) - 26.0183125) < 1e-6
    assert abs(float(cells[(0, "A")]["mean_points"]) - 24.8865) < 1e-6
    assert abs(float(cells[(0, "C")]["mean_points"]) - 18.765375) < 1e-6

    contrasts = {(int(r["bias"]), r["play"]): r for r in _rows("contrasts.csv")}
    assert len(contrasts) == 12
    plus = contrasts[(1, "B")]
    assert abs(float(plus["est_points"]) - (-81.314625)) < 1e-6
    assert abs(float(plus["ci_lo"]) - (-83.1956125)) < 1e-6
    assert abs(float(plus["ci_hi"]) - (-79.45101406)) < 1e-6
    assert abs(float(plus["p_holm"]) - 0.0012) < 1e-9
    minus = contrasts[(-1, "B")]
    assert abs(float(minus["est_points"]) - (-2.0910625)) < 1e-6
    assert abs(float(minus["ci_lo"]) - (-3.681221875)) < 1e-6
    assert abs(float(minus["ci_hi"]) - (-0.482678125)) < 1e-6
    assert abs(float(minus["p_holm"]) - 0.036) < 1e-9

    variance = {r["term"]: r for r in _rows("variance.csv")}
    assert len(variance) == 9
    assert abs(float(variance["bias"]["eta2"]) - 0.4793134504) < 1e-9
    assert abs(float(variance["deal"]["eta2"]) - 0.09141798105) < 1e-9
    assert abs(float(variance["play"]["eta2"]) - 0.0005732406612) < 1e-9
    # The ordering stated in README/ARTICLE: bias first, deal fifth.
    order = sorted(variance.values(), key=lambda r: -float(r["eta2"]))
    assert [r["term"] for r in order] == [
        "bias",
        "deal×bias",
        "rotation_within_cell",
        "bias×play×deal",
        "deal",
        "deal×play",
        "bias×play",
        "play",
        "rotation",
    ]

    mechanical = {int(r["contract_level"]): r for r in _rows("mechanical_cost.csv")}
    assert len(mechanical) == 13
    assert abs(float(mechanical[6]["e_d1_plus"]) - (-39.58891109)) < 1e-6
    assert abs(float(mechanical[6]["e_d2_plus"]) - (-88.32242757)) < 1e-6
    assert mechanical[1]["e_d1_plus"] == ""
    assert mechanical[13]["e_d1_plus"] == ""


@pytest.mark.parametrize("name", ["R1_seed_split", "R2_median_metric", "R3_zero_bags", "R4_level_b_bids", "R5_never_nil", "R6_bid_noise"])
def test_robustness_verdicts_frozen(name):
    """Pin the six preregistered verdicts, including the two disagreements.

    Catches a rerun that silently turns R4 from disagree to agree (for example
    by changing the alternative bidding model or the agree rule), which would
    change the limitations in the README and article.
    """
    rows = {r["check"]: r for r in _rows("robustness.csv")}
    assert set(rows) == {"R1_seed_split", "R2_median_metric", "R3_zero_bags", "R4_level_b_bids", "R5_never_nil", "R6_bid_noise"}
    expected = {
        "R1_seed_split": "true",
        "R2_median_metric": "false",
        "R3_zero_bags": "true",
        "R4_level_b_bids": "false",
        "R5_never_nil": "true",
        "R6_bid_noise": "true",
    }
    assert rows[name]["agree"] == expected[name]
