#!/usr/bin/env python
"""Independent verifier for the committed summaries.

Recomputes the headline cell means, contrasts, variance shares and mechanical
costs from the compact per-board table, then compares them with the persisted
summaries. It never imports the plotting path and exits non-zero on any
mismatch.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys

import numpy as np

from spadescal.analysis import _contrast_table
from spadescal.experiment import canonical_json
from spadescal.variance import TERMS, variance_partition

FIGURES = (
    "fig_bias_play_heatmap.png",
    "fig_cost_of_error.png",
    "fig_error_cost_spikes.png",
    "fig_nil_ev_curve.png",
    "fig_variance_decomposition.png",
    "fig_bag_tax.png",
    "fig_play_response.png",
)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", default="artifacts")
    args = parser.parse_args(argv)
    root = args.artifacts
    summaries = os.path.join(root, "summaries")
    failures = []

    def check(name, ok, detail=""):
        status = "PASS" if ok else "FAIL"
        print(f"{status} {name}" + (f": {detail}" if detail else ""))
        if not ok:
            failures.append(name)

    with open(os.path.join(root, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    digest_input = {k: v for k, v in manifest.items() if k not in ("wall_clock_s", "commands", "digest")}
    recomputed = hashlib.sha256(canonical_json(digest_input).encode()).hexdigest()
    check("manifest_digest", recomputed == manifest["digest"])

    table_path = os.path.join(summaries, "board_cells.npz")
    with open(table_path, "rb") as fh:
        table_sha = hashlib.sha256(fh.read()).hexdigest()
    check("board_table_checksum", table_sha == manifest.get("board_cells_sha256"), table_sha[:12])
    table = np.load(table_path)
    cells = table["cells"].astype(float)
    contracts = table["contracts"].astype(int)
    mech = table["mech"].astype(float)

    cell_rows = read_csv(os.path.join(summaries, "cells.csv"))
    cell_mean = cells.mean(axis=(0, 3))
    ok = True
    for row in cell_rows:
        bi = list(manifest["biases"]).index(int(row["bias"]))
        pi = list(manifest["play_levels"]).index(row["play"])
        ok &= abs(float(row["mean_points"]) - cell_mean[bi, pi]) < 1e-4
    check("cells_recompute", ok)

    board_cell = cells.mean(axis=3)
    B = int(manifest["bootstrap_B"])
    rng = np.random.default_rng(int(manifest["master_seed"]) + 202)
    ests, los, his, p_raw, p_holm, _ = _contrast_table(board_cell, B, rng)
    contrast_rows = read_csv(os.path.join(summaries, "contrasts.csv"))
    ok = len(contrast_rows) == 12
    for k, row in enumerate(contrast_rows):
        ok &= abs(float(row["est_points"]) - ests[k]) < 1e-6
        ok &= abs(float(row["p_raw"]) - p_raw[k]) < 1e-9
        ok &= abs(float(row["p_holm"]) - p_holm[k]) < 1e-9
    check("contrasts_recompute", ok)

    part = variance_partition(cells)
    variance_rows = read_csv(os.path.join(summaries, "variance.csv"))
    ok = len(variance_rows) == len(TERMS)
    for row in variance_rows:
        term = row["term"]
        ok &= abs(float(row["ss"]) - part[term]["ss"]) <= 1e-6 * max(1.0, abs(part[term]["ss"]))
        ok &= abs(float(row["eta2"]) - part[term]["eta2"]) < 1e-6
    check("variance_recompute", ok)

    rows = {int(r["contract_level"]): r for r in read_csv(os.path.join(summaries, "mechanical_cost.csv"))}
    ok = True
    for c, row in rows.items():
        mask = contracts == c
        if not mask.any():
            continue
        values = mech[mask]
        for key, column in (("e_d1_plus", 0), ("e_d2_plus", 2), ("e_d2_minus", 3)):
            if row[key] != "":
                ok &= abs(float(row[key]) - values[:, column].mean()) < 1e-4
    check("mechanical_recompute", ok)

    # The headline contrasts must be the cells difference, not a re-fit.
    b_plus = list(manifest["biases"]).index(1)
    b_minus = list(manifest["biases"]).index(-1)
    b_zero = list(manifest["biases"]).index(0)
    p_b = list(manifest["play_levels"]).index("B")
    headline = cell_mean[b_plus, p_b] - cell_mean[b_zero, p_b]
    check("headline_plus_one_level_b", abs(headline - ests[7]) < 1e-9, f"{headline:.4f}")
    headline_minus = cell_mean[b_minus, p_b] - cell_mean[b_zero, p_b]
    check("headline_minus_one_level_b", abs(headline_minus - ests[4]) < 1e-9, f"{headline_minus:.4f}")

    figures_dir = os.path.join(root, "figures")
    missing = [name for name in FIGURES if not os.path.exists(os.path.join(figures_dir, name))]
    small = [
        name
        for name in FIGURES
        if os.path.exists(os.path.join(figures_dir, name))
        and os.path.getsize(os.path.join(figures_dir, name)) < 20_000
    ]
    check("figures_present", not missing and not small, f"{len(FIGURES)} files")

    report = os.path.join(root, "reports", "index.html")
    explorer = os.path.join(root, "reports", "hand_explorer.html")
    check("report_present", os.path.exists(report) and os.path.exists(explorer))

    if os.path.exists(explorer):
        html = open(explorer, encoding="utf-8").read()
        start = html.find("const GOLDEN = ") + len("const GOLDEN = ")
        end = html.find(";\n", start)
        embedded = json.loads(html[start:end])
        with open(os.path.join(summaries, "golden_hands.json"), encoding="utf-8") as fh:
            expected = json.load(fh)
        check("explorer_golden_table", embedded == expected, f"{len(embedded.get('hands', []))} hands")
        check("explorer_size", os.path.getsize(explorer) < 2_000_000)

    print(f"verify: {len(failures)} failure(s)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
