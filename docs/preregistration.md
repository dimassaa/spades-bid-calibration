# Preregistration — spades-bid-calibration

Status: frozen before the full campaign. Any change after the first `make full`
run must be recorded as a deviation and the digest must change.

Date of record: 2026-11-29. Variant: `PAGAT-BASIC-4P-2026`.

## Hypotheses and decision rules

Unit: one board (52 cards, four seats), scored for NS. `mu(b, p)` is expected NS
points at per-seat bid bias `b in {-2..+2}` and play level `p in {A, B, C}`.

| ID | Hypothesis | Metric | Direction | Test | Decision rule |
|---|---|---|---|---|---|
| H1 | The score is non-monotone in bid bias with an interior maximum below 0 | `mu(b, B)` | `mu(+1) < mu(0) < mu(-1)` | two one-sided paired bootstrap tests, both required; DiD secondary | supported iff both one-sided p-values satisfy Holm at alpha=0.05 inside Family 1, both point estimates have the predicted sign, and both 95% CIs exclude 0 |
| H2 | A one-step overbid costs more than a one-step underbid at every play level | `D(p) = [mu(+1,p)-mu(0,p)] - [mu(0,p)-mu(-1,p)]` | `D(p) < 0` for all p | paired bootstrap, Holm over 3 levels | supported iff all three Holm p < 0.05 and all three estimates are negative |
| H3 | The bid axis explains a non-trivial share of variance | `eta2_bid` | > 0.05 | bootstrap CI over boards | point estimate with CI, no significance claim |
| H4 | The bid axis explains less than 10% of variance | `eta2_bid` | <= 0.10 | bootstrap CI | a CI entirely below 0.10 is a publishable null |
| H5 | Stronger play scores better at the unbiased contract | `mu(0,C) - mu(0,A)` | > 0 | paired bootstrap, Holm over 3 play contrasts | supported iff the Holm p < 0.05 and the estimate is positive |
| H6 | Play level explains less than 5% of variance | `eta2_play` | <= 0.05 | bootstrap CI | a CI entirely below 0.05 is a null |
| H7 | At c >= 3 the two-step overbid cost exceeds the two-step underbid cost only in the stated margins | `E2+/E2-` per margin | >= 2 at m in {0,+1}; < 1 at m in {-2,-1}; 1 at m >= 2 and m <= -3 | exact arithmetic | descriptive per margin and level |
| H8 | Forced bids do not change play at level A, but do at B and C | residual of the forced-bid cost | approx 0 for A, > 0 for B,C | paired bootstrap | supported iff the A residual CI contains 0 and the B residual CI excludes 0 |
| H9 | The nil boundary lies below `p0 = 0.5` for low-mu hands | realised boundary in `(mu_hat, p0)` space | boundary below 0.5 where mu is low | exact computation on the bidding MC | descriptive primary; a bootstrap comparison with the 0.5 line only if the prereg gate passes |

## Families and multiplicity

- Family 1: the 12 bias-vs-reference contrasts (4 biases x 3 levels), Holm at
  alpha = 0.05. H1 is tested inside it by its two members (+1 vs 0 and -1 vs 0
  at play B).
- Family 2: the 3 play-level contrasts at b = 0 (H5).
- Family 3: the 3 DiD contrasts (H2), exact linear combinations of Family 1
  members, secondary and dependent.
- H3, H4, H6, H7, H8, H9 are descriptive, no correction; every table says so.

No effect is called "significant"; the report states whether a 95% interval
excludes zero. A null result is accepted and reported.

## Estimands and metrics

Primary: `mu(b,p)` over boards of the rotation-averaged cell score; bias
contrast `Delta(b,p) = mu(b,p) - mu(0,p)`; `eta2` shares over the
`n x 15 x 4` observations. Secondary: realised margin, mechanical cost
`E1+, E1-, E2+, E2-`, bags per deal, bid error, nil rate and nil success.
All point estimates are board means; no ratio estimators.

## Sample size, MDE, and stopping

Pilot provenance: 150 boards, level A only, `K_bid = 2048`, seed 20261129,
superseded one-seat convention; paired board SDs 35.8, 44.4, 47.9, 60.0.

`MDE = 2.802 * sigma / sqrt(n)`. With the largest pilot SD 60.0, a 1.25 safety
factor for un-piloted levels B/C and the per-player design gives
`sigma_plan = 75.0`; at a 5-point target, `n = (2.802*75/5)^2 = 1,767`, rounded
to **n = 4,000**. `SE = 1.19`, 95% CI `+/-2.32`, `MDE_80 = 3.32` points.

Preregistration gate: `scripts/pilot_power.py` runs 300 boards with all 15
cells and reports `sigma_delta` per contrast. If any `sigma_delta > 90`,
`n = (2.802*90/5)^2 = 2,545 < 4,000` still suffices; if any `> 113` the study
is descriptive and no "detected / not detected" language is used. The manifest
records the prereg commit and the reported sigmas.

Stopping rule: exactly one full run at `n = 4,000`, `K_bid = 8,192`. No optional
stopping and no re-run in response to results. The split-half gate is evaluated
once: disagreement <= 4% with Wilson upper bound <= 5%, otherwise `K_bid` rises
to 16,384 and the run repeats once.

## Exclusions and fixed choices

- Boards with a clamped bid are retained and flagged; `clamp_rate` and a
  sensitivity run excluding flagged boards are reported.
- The nil configuration is fixed at b = 0 and held across arms; contrasts
  condition on it. Nil switching is reported separately by the never-nil arm.
- All five biases, three levels, four rotations, three metrics, `K_bid`, the
  nil threshold (`EV_nil > EV_num`), the arbitration rule, the Holm families
  and the robustness list are fixed before the run.
- The robustness subsamples are the first 500 boards for R4/R5 and the first
  40 boards for R6, by board index. Smoke uses smaller subsamples.
- Deals are i.i.d.; no board is excluded for any outcome.

## Robustness agree rules

R1 independent seed split: both half-sample estimates lie inside the full 95%
CI of the corresponding contrast. R2 median metric: the sign of all 12 bias
contrasts is unchanged. R3 zero bags: every contrast shifts by less than one
MDE (3.32) on boards with no bag-threshold crossing; crossing boards are
reported separately and may move by 100 points. R4 level-B bidding: contracts
differ on < 10% of boards or the headline contrasts differ by < 1 MDE. R5
never-nil: the b = +1 and b = -1 contrasts differ by < 1 MDE. R6 bidding noise:
contract disagreement at `K_bid = 131,072` is <= 3% of player-bids.

## Analysis code and provenance

`src/spadescal/` at the commit that also carries this file; the manifest records
`code_sha256`, the config digest, the master seed, package versions and
commands. The verifier recomputes cells, contrasts, variance shares and
mechanical costs from `artifacts/summaries/board_cells.npz` without the
plotting path.
