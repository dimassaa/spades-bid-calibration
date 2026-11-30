"""Static, self-contained HTML report built from committed summaries.

The report inlines every figure as base64 and contains no external request, so
it opens from ``file://``. Numbers come from ``artifacts/summaries``; nothing is
typed by hand.
"""

from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import os

from .figures import FIGURES, make_all
from .golden import write_explorer

CSS = """
:root { color-scheme: light; }
body { font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       max-width: 980px; margin: 2rem auto; padding: 0 1rem; color: #1b1b1b; line-height: 1.45; }
h1 { font-size: 1.7rem; margin-bottom: .2rem; }
h2 { font-size: 1.2rem; margin-top: 2rem; border-bottom: 1px solid #ddd; padding-bottom: .2rem; }
.sub { color: #555; margin-top: 0; }
figure { margin: 1.4rem 0; }
figure img { width: 100%; height: auto; border: 1px solid #eee; }
figcaption { color: #444; font-size: .88rem; margin-top: .35rem; }
table { border-collapse: collapse; width: 100%; font-size: .85rem; margin: .8rem 0 1.2rem; }
th, td { border: 1px solid #e3e3e3; padding: .25rem .45rem; text-align: right; }
th:first-child, td:first-child { text-align: left; }
code { background: #f4f4f4; padding: .05rem .25rem; }
.note { background: #f7f7f7; border-left: 3px solid #0072B2; padding: .6rem .9rem; font-size: .88rem; }
"""


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def table(rows, columns, headers=None):
    headers = headers or columns
    out = ["<table><thead><tr>"]
    out.extend(f"<th>{html.escape(h)}</th>" for h in headers)
    out.append("</tr></thead><tbody>")
    for row in rows:
        out.append("<tr>")
        out.extend(f"<td>{html.escape(str(row[c]))}</td>" for c in columns)
        out.append("</tr>")
    out.append("</tbody></table>")
    return "".join(out)


def _img(path):
    with open(path, "rb") as fh:
        data = base64.b64encode(fh.read()).decode("ascii")
    return f"data:image/png;base64,{data}"


def build(artifacts_dir: str, out_dir: str) -> str:
    summaries = os.path.join(artifacts_dir, "summaries")
    figures_dir = os.path.join(artifacts_dir, "figures")
    if not all(os.path.exists(os.path.join(figures_dir, name)) for name in FIGURES):
        make_all(summaries, figures_dir)
    with open(os.path.join(artifacts_dir, "manifest.json"), encoding="utf-8") as fh:
        manifest = json.load(fh)
    cells = read_rows(os.path.join(summaries, "cells.csv"))
    contrasts = read_rows(os.path.join(summaries, "contrasts.csv"))
    variance = read_rows(os.path.join(summaries, "variance.csv"))
    mechanical = read_rows(os.path.join(summaries, "mechanical_cost.csv"))
    robustness = read_rows(os.path.join(summaries, "robustness.csv"))
    n = manifest["n_boards"]

    captions = {
        "fig_bias_play_heatmap.png": "n = {n} boards, 4 rotations per cell; points per deal; annotation shows mean ± half-width of the 95% paired-bootstrap interval.".format(n=n),
        "fig_cost_of_error.png": "Exact scorer on every board at b = 0; points per deal vs the unbiased contract; band is the 95% bootstrap interval for the two-step overbid. The c = 2 and c = 3 two-step underbids are counterfactual arms: no no-nil partnership holds contract 0 or 1.",
        "fig_error_cost_spikes.png": "Level A, n = {n} boards; each board's rotation-averaged score change. No interval is shown; the mass at zero and the −130 spike at a made contract are the finding, not the mean.".format(n=n),
        "fig_nil_ev_curve.png": "All 4n = {n} player-deals at b = 0; bins 0.05 tricks wide; whiskers are 95% normal intervals of the binned gap.".format(n=4 * n),
        "fig_variance_decomposition.png": "Associational share of total variance over {n} × 15 × 4 observations within this policy class, not a share of Spades; whiskers are 95% board-bootstrap intervals.".format(n=n),
        "fig_bag_tax.png": "Level B; bags per deal and the induced tax in points per deal (−10 per bag); n = {n} boards; no interval is shown (descriptive cell means).".format(n=n),
        "fig_play_response.png": "Mechanical cost (black) versus realised total cost (colour) at each play level; points per deal; n = {n} boards; no interval is shown.".format(n=n),
    }

    fig_html = []
    for name in FIGURES:
        fig_html.append(
            f'<figure><img alt="{html.escape(name)}" src="{_img(os.path.join(figures_dir, name))}">'
            f"<figcaption>{html.escape(captions[name])}</figcaption></figure>"
        )

    doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Spades bid calibration — report</title>
<style>{CSS}</style></head>
<body>
<h1>Spades bid calibration</h1>
<p class="sub">Frozen variant {html.escape(manifest['variant_id'])}; n = {n} duplicated boards,
K_bid = {manifest['K_bid']}, master seed {manifest['master_seed']}. Mode: {html.escape(manifest['mode'])}.
This page is generated from the committed summaries; every number below has a source file.</p>

<p class="note">Headline values are reported with 95% intervals. No effect is called
"significant"; the statement is whether an interval excludes zero. The variance share is
defined over the {n} × 15 × 4 observations of this policy grid, never as a share of "Spades".
The preregistered 300-board <code>sigma_delta</code> gate was not executed (its script is
absent); the MDE uses the pilot sigma and no gate-passed claim is made.
The interactive bid advisor is <a href="hand_explorer.html">hand_explorer.html</a>; its static
fallback is the nil-EV figure.</p>

<h2>Cell means</h2>
{table(cells, ["bias", "play", "n_boards", "mean_points", "ci_lo", "ci_hi", "sd_points", "mean_bags", "bid_made_rate"])}

<h2>Bias contrasts vs b = 0</h2>
<p>Family 1: 12 bias-vs-reference contrasts, Holm at α = 0.05.</p>
{table(contrasts, ["bias", "play", "est_points", "ci_lo", "ci_hi", "p_raw", "p_holm"])}

<h2>Figures</h2>
{''.join(fig_html)}

<h2>Mechanical cost of a bid error</h2>
{table(mechanical, ["contract_level", "e_d1_plus", "e_d1_minus", "e_d2_plus", "e_d2_minus", "n_uncrossed"])}

<h2>Variance decomposition</h2>
{table(variance, ["term", "ss", "eta2", "ci_lo", "ci_hi"])}

<h2>Robustness</h2>
{table(robustness, ["check", "estimate", "agree", "note"])}

<h2>Reproducibility</h2>
<p>Manifest digest <code>{html.escape(manifest['digest'])}</code>; config digest is printed by the
driver at start and end. <code>make verify</code> recomputes the cell means, contrasts, variance
shares and mechanical costs from <code>summaries/board_cells.npz</code> without this plotting path.</p>
</body></html>"""

    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, "index.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(doc)
    write_explorer(summaries, out_dir)
    return path


def main(argv=None) -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", default="artifacts")
    parser.add_argument("--out", default="reports")
    args = parser.parse_args(argv)
    path = build(args.artifacts, args.out)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
