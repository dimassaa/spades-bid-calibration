# Results

Status: Phase A skeleton. The full campaign has not been run. No number in this
file is a result yet; every table below is filled in Phase C from the committed
artifacts, and `make verify` must pass on those artifacts before publication.

## Artifact map

| Artifact | Contents |
|---|---|
| `artifacts/manifest.json` | config digest, seeds, versions, commands, wall clock |
| `artifacts/summaries/cells.csv` | 15 cells: mean, 95% CI, SD, bags, made rate |
| `artifacts/summaries/contrasts.csv` | 12 bias contrasts vs b = 0, p_raw, Holm |
| `artifacts/summaries/mechanical_cost.csv` | 13 contract levels x 4 closed-form costs |
| `artifacts/summaries/margins.csv` | 27 realised margin rows |
| `artifacts/summaries/variance.csv` | 9-term variance partition with CIs |
| `artifacts/summaries/nil_curve.csv` | 121 mu-hat bins, nil-numeric gap and nil rate |
| `artifacts/summaries/nil_realised.csv` | nil count, success, Wilson interval by level |
| `artifacts/summaries/robustness.csv` | R1-R6 with agree/disagree |
| `artifacts/summaries/deals_summary.json` | n, seed, K_bid, wall clock, clamp rate |
| `artifacts/summaries/board_cells.npz` | committed board x cell table used by the verifier |
| `artifacts/figures/*.png` | seven 300 dpi figures |
| `reports/index.html` | self-contained static report |

## Headline

{{RESULTS_HEADLINE}}

## Cells and contrasts

{{RESULTS_CELLS}}

## Mechanical cost

{{RESULTS_MECHANICAL}}

## Variance

{{RESULTS_VARIANCE}}

## Nil

{{RESULTS_NIL}}

## Robustness

{{RESULTS_ROBUSTNESS}}

## Timings on the reference machine

{{RESULTS_TIMINGS}}
