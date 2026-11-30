"""Publication figures, generated only from committed summaries.

Okabe-Ito palette, 300 dpi, no grid, thin spines, direct labels. Every function
reads a summary CSV (or the committed board table) so `make report` can rebuild
the figures without rerunning the experiment.
"""

from __future__ import annotations

import argparse
import csv
import os

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402

PALETTE = {
    "orange": "#E69F00",
    "sky": "#56B4E9",
    "green": "#009E73",
    "yellow": "#F0E442",
    "blue": "#0072B2",
    "vermillion": "#D55E00",
    "purple": "#CC79A7",
    "black": "#000000",
}
DIVERGING = LinearSegmentedColormap.from_list("oi_div", [PALETTE["blue"], "#FFFFFF", PALETTE["vermillion"]])

FIGURES = (
    "fig_bias_play_heatmap.png",
    "fig_cost_of_error.png",
    "fig_error_cost_spikes.png",
    "fig_nil_ev_curve.png",
    "fig_variance_decomposition.png",
    "fig_bag_tax.png",
    "fig_play_response.png",
)

plt.rcParams.update(
    {
        "font.size": 9,
        "axes.titlesize": 10,
        "axes.labelsize": 9,
        "legend.fontsize": 8,
        "xtick.labelsize": 8,
        "ytick.labelsize": 8,
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.grid": False,
        "figure.dpi": 300,
        "savefig.dpi": 300,
    }
)


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _num(value, default=np.nan):
    return default if value in ("", None) else float(value)


def _save(fig, out_dir, name):
    path = os.path.join(out_dir, name)
    fig.savefig(path, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path


def fig_bias_play_heatmap(summaries, out_dir):
    rows = read_rows(os.path.join(summaries, "cells.csv"))
    biases = sorted({int(r["bias"]) for r in rows})
    levels = [r["play"] for r in rows if int(r["bias"]) == biases[0]]
    mean = np.zeros((len(biases), len(levels)))
    half = np.zeros_like(mean)
    for r in rows:
        i = biases.index(int(r["bias"]))
        j = levels.index(r["play"])
        mean[i, j] = float(r["mean_points"])
        half[i, j] = (float(r["ci_hi"]) - float(r["ci_lo"])) / 2
    fig, ax = plt.subplots(figsize=(5.2, 3.6))
    lim = max(1.0, float(np.abs(mean).max()))
    im = ax.imshow(mean, cmap=DIVERGING, vmin=-lim, vmax=lim, aspect="auto")
    for i in range(len(biases)):
        for j in range(len(levels)):
            ax.text(j, i, f"{mean[i, j]:.1f}\n±{half[i, j]:.1f}", ha="center", va="center", fontsize=8)
    ax.set_xticks(range(len(levels)), levels)
    ax.set_yticks(range(len(biases)), [f"{b:+d}" for b in biases])
    ax.set_xlabel("play level")
    ax.set_ylabel("bid bias b (each NS seat)")
    ax.set_title("NS points per deal, 15 cells (mean ±95% CI)")
    fig.colorbar(im, ax=ax, shrink=0.8, label="points/deal")
    return _save(fig, out_dir, FIGURES[0])


def fig_cost_of_error(summaries, out_dir):
    rows = read_rows(os.path.join(summaries, "mechanical_cost.csv"))
    c = np.array([int(r["contract_level"]) for r in rows])
    series = {
        "one step up": ("e_d1_plus", PALETTE["blue"]),
        "one step down": ("e_d1_minus", PALETTE["sky"]),
        "two steps up": ("e_d2_plus", PALETTE["vermillion"]),
        "two steps down": ("e_d2_minus", PALETTE["orange"]),
    }
    fig, ax = plt.subplots(figsize=(6.0, 4.0))
    for label, (key, color) in series.items():
        values = np.array([_num(r[key]) for r in rows])
        ax.plot(c, values, marker="o", ms=3, lw=1.4, color=color, label=label)
        valid = np.nonzero(~np.isnan(values))[0]
        if valid.size:
            ax.annotate(label, (c[valid[-1]], values[valid[-1]]), xytext=(4, 0), textcoords="offset points", fontsize=8, color=color)
    band = np.array([_num(r["ci_lo"]) for r in rows]), np.array([_num(r["ci_hi"]) for r in rows])
    ax.fill_between(c, band[0], band[1], color=PALETTE["vermillion"], alpha=0.15, lw=0, label="two step up, 95% CI")
    ax.axhline(0, color="0.3", lw=0.6)
    ax.set_xlabel("contract level c")
    ax.set_ylabel("points per deal vs bidding c")
    ax.set_title("Mechanical cost of a bid error (exact scorer, all boards)")
    return _save(fig, out_dir, FIGURES[1])


def fig_error_cost_spikes(summaries, out_dir):
    table = np.load(os.path.join(summaries, "board_cells.npz"))
    cells = table["cells"].astype(float)
    base = cells[:, 2, 0, :].mean(axis=1)
    plus = cells[:, 3, 0, :].mean(axis=1) - base
    minus = cells[:, 1, 0, :].mean(axis=1) - base
    fig, ax = plt.subplots(figsize=(6.0, 3.6))
    bins = np.arange(-240, 81, 10)
    ax.hist(plus, bins=bins, color=PALETTE["vermillion"], alpha=0.65, label="b = +1 (overbid)")
    ax.hist(minus, bins=bins, color=PALETTE["blue"], alpha=0.6, label="b = −1 (underbid)")
    ax.set_yscale("log")
    ax.set_xlabel("per-deal score change vs b = 0 (points)")
    ax.set_ylabel("boards (log scale)")
    ax.set_title("The cost is a spike, not a mean (level A, n boards)")
    ax.legend(frameon=False)
    return _save(fig, out_dir, FIGURES[2])


def fig_nil_ev_curve(summaries, out_dir):
    rows = [r for r in read_rows(os.path.join(summaries, "nil_curve.csv")) if int(r["count"]) > 0]
    x = np.array([float(r["mu_bin"]) for r in rows])
    y = np.array([_num(r["mean_gap"]) for r in rows])
    lo = np.array([_num(r["gap_lo"]) for r in rows])
    hi = np.array([_num(r["gap_hi"]) for r in rows])
    size = np.array([int(r["count"]) for r in rows])
    fig, ax = plt.subplots(figsize=(6.0, 3.8))
    ax.errorbar(x, y, yerr=[y - lo, hi - y], fmt="none", ecolor=PALETTE["sky"], elinewidth=1, alpha=0.8)
    ax.scatter(x, y, s=8 + size / max(1, size.max()) * 60, color=PALETTE["blue"], zorder=3, label="binned player-deals")
    ax.axhline(0, color=PALETTE["vermillion"], lw=1, ls="--", label="nil EV = numeric EV")
    ax.set_xlabel("mean simulated tricks μ̂ (binned, width 0.05)")
    ax.set_ylabel("EV(nil) − EV(best numeric)")
    ax.set_title("Where nil wins (all 4 seats, b = 0)")
    ax.legend(frameon=False)
    return _save(fig, out_dir, FIGURES[3])


def fig_variance_decomposition(summaries, out_dir):
    rows = read_rows(os.path.join(summaries, "variance.csv"))
    terms = [r["term"] for r in rows]
    eta = np.array([float(r["eta2"]) for r in rows])
    lo = np.array([_num(r["ci_lo"]) for r in rows])
    hi = np.array([_num(r["ci_hi"]) for r in rows])
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    colors = [PALETTE["blue"], PALETTE["vermillion"], PALETTE["green"], PALETTE["orange"], PALETTE["sky"], PALETTE["purple"], PALETTE["yellow"], PALETTE["black"], "0.65"]
    left = 0.0
    for i, (term, value) in enumerate(zip(terms, eta)):
        ax.barh(0, value, left=left, color=colors[i % len(colors)], edgecolor="white", height=0.5)
        if value > 0.015:
            ax.text(left + value / 2, 0, term, ha="center", va="center", fontsize=7, rotation=0)
        left += value
    centers = np.cumsum(eta) - eta / 2
    ax.errorbar(centers, np.zeros_like(centers), xerr=[eta - lo, hi - eta], fmt="none", ecolor="black", elinewidth=0.8, capsize=2)
    ax.set_yticks([])
    ax.set_xlim(0, 1)
    ax.set_xlabel("share of total variance over n boards × 15 cells × 4 rotations")
    ax.set_title("Associational variance partition: deal, bias, play (share of total variance in this grid)")
    return _save(fig, out_dir, FIGURES[4])


def fig_bag_tax(summaries, out_dir):
    rows = [r for r in read_rows(os.path.join(summaries, "cells.csv")) if r["play"] == "B"]
    biases = np.array([int(r["bias"]) for r in rows])
    bags = np.array([float(r["mean_bags"]) for r in rows])
    order = np.argsort(biases)
    biases, bags = biases[order], bags[order]
    # Two stacked panels instead of a dual axis: the standard forbids two y
    # scales, and the tax is exactly -10 points per bag.
    fig, (ax, ax2) = plt.subplots(2, 1, figsize=(5.4, 4.4), sharex=True)
    ax.plot(biases, bags, marker="o", color=PALETTE["green"], label="bags per deal")
    ax.set_ylabel("bags per deal")
    ax.set_title("Underbidding buys bags; each bag costs 10 points (level B)")
    ax2.plot(biases, -10 * bags, marker="s", color=PALETTE["vermillion"], label="bag tax")
    ax2.set_ylabel("bag tax (points/deal)")
    ax2.set_xlabel("bid bias b (each NS seat)")
    ax.legend(frameon=False, loc="upper right")
    ax2.legend(frameon=False, loc="upper right")
    return _save(fig, out_dir, FIGURES[5])


def fig_play_response(summaries, out_dir):
    contrasts = read_rows(os.path.join(summaries, "contrasts.csv"))
    mech = read_rows(os.path.join(summaries, "mechanical_cost.csv"))
    total_plus = {r["play"]: float(r["est_points"]) for r in contrasts if int(r["bias"]) == 1}
    total_minus = {r["play"]: float(r["est_points"]) for r in contrasts if int(r["bias"]) == -1}
    mech_plus = np.nanmean([_num(r["e_d2_plus"]) for r in mech])
    mech_minus = np.nanmean([_num(r["e_d2_minus"]) for r in mech])
    levels = list(total_plus)
    fig, ax = plt.subplots(figsize=(5.8, 3.8))
    for k, level in enumerate(levels):
        ax.plot([mech_plus, total_plus[level]], [k + 0.12, k + 0.12], color="0.6", lw=2)
        ax.scatter([mech_plus], [k + 0.12], color=PALETTE["black"], zorder=3, s=28)
        ax.scatter([total_plus[level]], [k + 0.12], color=PALETTE["vermillion"], zorder=3, s=28)
        ax.plot([mech_minus, total_minus[level]], [k - 0.12, k - 0.12], color="0.6", lw=2)
        ax.scatter([mech_minus], [k - 0.12], color=PALETTE["black"], zorder=3, s=28, marker="s")
        ax.scatter([total_minus[level]], [k - 0.12], color=PALETTE["blue"], zorder=3, s=28, marker="s")
    ax.set_yticks(range(len(levels)), levels)
    ax.set_xlabel("points per deal (two-step error)")
    ax.set_ylabel("play level")
    ax.set_title("Mechanical (black) vs total cost (colour): play response")
    ax.scatter([], [], color=PALETTE["vermillion"], label="b = +1 total")
    ax.scatter([], [], color=PALETTE["blue"], label="b = −1 total")
    ax.legend(frameon=False, loc="best")
    return _save(fig, out_dir, FIGURES[6])


BUILDERS = (
    fig_bias_play_heatmap,
    fig_cost_of_error,
    fig_error_cost_spikes,
    fig_nil_ev_curve,
    fig_variance_decomposition,
    fig_bag_tax,
    fig_play_response,
)


def make_all(summaries_dir, figures_dir) -> list[str]:
    os.makedirs(figures_dir, exist_ok=True)
    return [builder(summaries_dir, figures_dir) for builder in BUILDERS]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--in", dest="summaries", default="artifacts/summaries")
    parser.add_argument("--out", dest="figures", default="artifacts/figures")
    args = parser.parse_args(argv)
    paths = make_all(args.summaries, args.figures)
    for path in paths:
        print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
