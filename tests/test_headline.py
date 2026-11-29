from __future__ import annotations

import json
import os

from spadescal.experiment import base_config, run

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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
