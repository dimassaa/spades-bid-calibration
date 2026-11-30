# Results — spades-bid-calibration

Status: final. Phase C, 2026-11-30. Every number below is read from a committed
artifact under `artifacts/summaries/`, `artifacts/manifest.json` or
`artifacts/smoke/`, or is arithmetic on those committed values; the traceability
table names the source of each. Stage timings measured at the Phase C gate and
the process wall from the campaign log are labelled as such in section 11. The
campaign is the single full run recorded in the manifest (`n = 4,000`,
`K_bid = 8,192`, master seed 20261129, config digest
`aea1aea400a73ca1e150031aa6747db595f23cbba5441b13a5a4cb7fa3c36aad`).

## 1. Experiments

| ID | Command | Configuration and seeds | n | Wall | Outputs |
|---|---|---|---|---|---|
| E1 | `python -m spadescal.cli run --full --workers 12 --out artifacts` | full, `K_bid=8,192`, `B=10,000` (2,000 for variance/mechanical), `master_seed=20261129`, `SeedSequence(master, spawn_key=(i,))` per board; 15 cells × 4 rotations | 4,000 boards, 240,000 cell-observations | 175.0 s in-loop; 282 s process | `artifacts/summaries/*`, `artifacts/figures/*.png`, `artifacts/reports/*`, `artifacts/manifest.json` |
| E2 | `python -m spadescal.cli run --smoke --workers 1 --out artifacts/smoke` | smoke, `K_bid=2,048`, `B=2,000`, same seed; 24 boards | 24 boards, 1,440 cell-observations | 3.44 s | `artifacts/smoke/summaries/*`, figures, reports |
| E3 | `make test` | pytest, reference machine | 99 tests | 17.6 s | console only |
| E4 | `make verify` | `scripts/verify.py --artifacts artifacts` | 12 checks | 1.4 s | console |
| E5 | `make figures` | `python -m spadescal.figures --in artifacts/summaries --out artifacts/figures` | 7 figures | 1.3 s | `artifacts/figures/*.png` |
| E6 | `make report` | `scripts/build_report.py --artifacts artifacts --out reports` | 2 pages | 0.4 s | `reports/index.html`, `reports/hand_explorer.html` |

E1 is the only source of results; E2 exists to exercise every code path and is
never reported. R4, R5 and R6 are sub-experiments inside E1: R4 re-bids 500
boards with a level-B Monte Carlo, R5 runs a never-nil arm on 500 boards, R6
recomputes bids at `K_bid = 131,072` on 40 boards. E3–E6 are verification and
presentation, not experiments.

### 1.1 Preregistration gate — not executed

The preregistration gate was **not executed**, and no gate-passed claim is made.
`scripts/pilot_power.py` does not exist in the repository, `make pilot` therefore
fails, and the manifest carries no `sigma_delta` field. The gate's 300-board run
and its decision cannot be confirmed from artifacts (D1). It is not run
retrospectively either: the campaign has already been analysed, so a
`sigma_delta` computed now would be a descriptive re-analysis, not the
pre-campaign gate the preregistration requires. Deviation D13 records the same
missing-script defect.

Environment of record: Python 3.12.14, NumPy 2.5.5, Linux, 12 workers;
`measured_us_per_playout = 15.99` in the manifest. The reference machine is the
one on which E1 ran; per-stage timings are in section 11.

## 2. Headline

The primary estimand is the paired bias contrast at play level B, which the
preregistration names for H1: `Delta(b,B) = mu(b,B) - mu(0,B)`, n = 4,000
paired boards. Bias is applied to each numeric NS seat independently, so a
one-step shift moves the partnership contract by two tricks (one on the 75 nil
boards).

| Quantity | Estimate | 95% CI | n | Holm p |
|---|---|---|---|---|
| Δ(+1,B): one-step-per-partner overbid | −81.31 points/deal | −83.20 to −79.45 | 4,000 | 0.0012 |
| Δ(−1,B): one-step-per-partner underbid | −2.09 points/deal | −3.68 to −0.48 | 4,000 | 0.036 |
| Δ(+2,B): two-step-per-partner overbid | −129.08 points/deal | −130.64 to −127.52 | 4,000 | 0.0012 |
| Δ(−2,B): two-step-per-partner underbid | −22.47 points/deal | −24.25 to −20.70 | 4,000 | 0.0012 |

Source: `contrasts.csv`, rows `bias ∈ {+1,−1,+2,−2}`, `play = B`. Holm
adjustment is within Family 1 (12 bias-vs-reference contrasts).

Headline sentence as published: "asking both partners to bid one trick higher
than the calibrated policy cost 81.31 points per deal at contract-aware play
(mean contrast −81.31, 95% CI −83.20 to −79.45, n = 4,000 paired boards), while
asking both to bid one trick lower cost 2.09 points (95% CI −3.68 to −0.48)."

The variance decomposition is deliberately **not** part of this headline. It is
an associational partition of this grid, and bid bias enters first as a mediator
of the deal; section 7 states the ordering and why the bid/deal pair cannot be
read as a ratio of importance.

## 3. Cells

Mean NS points per deal, 95% paired-bootstrap CI, per-deal SD, mean bags and the
fraction of cells where the contract was made; n = 4,000 boards per cell,
averaged over four rotations. Source: `cells.csv`.

| Bias | Play | Mean | 95% CI | SD | Bags | Made |
|---|---|---|---|---|---|---|
| −2 | A | −0.68 | −2.12 to 0.81 | 47.3 | 3.41 | 0.999 |
| −2 | B | 5.64 | 4.29 to 6.98 | 43.0 | 2.71 | 0.996 |
| −2 | C | −0.97 | −2.38 to 0.45 | 44.9 | 3.38 | 0.986 |
| −1 | A | 23.51 | 22.21 to 24.83 | 42.2 | 2.12 | 0.993 |
| −1 | B | 26.02 | 24.83 to 27.22 | 38.5 | 1.80 | 0.982 |
| −1 | C | 20.25 | 18.98 to 21.56 | 41.4 | 2.15 | 0.954 |
| 0 | A | 24.89 | 23.37 to 26.41 | 49.4 | 0.59 | 0.762 |
| 0 | B | 28.11 | 26.67 to 29.54 | 46.6 | 0.62 | 0.774 |
| 0 | C | 18.77 | 17.10 to 20.42 | 53.0 | 0.76 | 0.700 |
| +1 | A | −61.02 | −62.51 to −59.50 | 47.6 | 0.03 | 0.140 |
| +1 | B | −53.21 | −54.78 to −51.64 | 52.0 | 0.05 | 0.181 |
| +1 | C | −44.15 | −46.12 to −42.15 | 63.5 | 0.11 | 0.232 |
| +2 | A | −101.54 | −102.11 to −100.97 | 18.3 | 0.01 | 0.002 |
| +2 | B | −100.97 | −101.59 to −100.36 | 19.8 | 0.01 | 0.004 |
| +2 | C | −97.09 | −98.08 to −96.07 | 32.8 | 0.01 | 0.024 |

## 4. Bias contrasts

All 12 bias-vs-reference contrasts, Family 1, Holm within the family. Source:
`contrasts.csv`.

| Bias | Play | Estimate | 95% CI | p (Holm) |
|---|---|---|---|---|
| −2 | A | −25.57 | −27.63 to −23.50 | 0.0012 |
| −2 | B | −22.47 | −24.25 to −20.70 | 0.0012 |
| −2 | C | −19.73 | −21.74 to −17.76 | 0.0012 |
| −1 | A | −1.38 | −3.28 to 0.58 | 0.2176 |
| −1 | B | −2.09 | −3.68 to −0.48 | 0.0360 |
| −1 | C | +1.48 | −0.33 to 3.25 | 0.2176 |
| +1 | A | −85.91 | −87.75 to −84.03 | 0.0012 |
| +1 | B | −81.31 | −83.20 to −79.45 | 0.0012 |
| +1 | C | −62.92 | −65.09 to −60.70 | 0.0012 |
| +2 | A | −126.43 | −128.03 to −124.86 | 0.0012 |
| +2 | B | −129.08 | −130.64 to −127.52 | 0.0012 |
| +2 | C | −115.86 | −117.79 to −113.96 | 0.0012 |

The difference-in-differences values quoted in the article,
`D(p) = Delta(+1,p) − Delta(−1,p)`, are arithmetic on this table: D(A) =
−84.53, D(B) = −79.22, D(C) = −64.40. Family 3 has no rows in `contrasts.csv`,
so no Family-3 p-value or interval is committed. H2 is therefore **not tested**
in this report: the three values are descriptive arithmetic on Family 1 and
carry no decision (D2).

## 5. Exact cost of a bid error

Closed forms before the bag term, for a no-nil partnership with contract `c`,
tricks `T`, margin `m = T − c`. Positive means the shifted contract gains.
Source: `src/spadescal/analysis.py::closed_form`, reproduced in
`mechanical_cost.csv` by the exact scorer.

| Margin m | Δ¹⁺ | Δ¹⁻ | Δ²⁺ | Δ²⁻ |
|---|---|---|---|---|
| m ≥ 2 | +9 | −9 | +18 | −18 |
| m = 1 | +9 | −9 | −(20c+21) | −18 |
| m = 0 | −(20c+10) | −9 | −(20c+20) | −18 |
| m = −1 | −10 | +(20c−10) | −20 | +(20c−19) |
| m = −2 | −10 | +10 | −20 | +(20c−20) |
| m ≤ −3 | −10 | +10 | −20 | +20 |

Coverage: exact for `c − 2 ≥ 1`, i.e. contract levels 3 and above, and only when
no bag decade is crossed; the crossing adjustment is
`100*(floor((g0+g)/10) − floor((g0+g')/10))`. The realised b = 0 contracts are
2–12 (counts below); no board realises 1 or 13. At c = 2 the two-step underbid
requires contract 0, which the bid rule forbids (each numeric bid ≥ 1), so that
entry is a counterfactual bound. The c = 3 two-step underbid is also
unreachable: every no-nil partnership has a bid-1 seat (3 = 1 + 2), the −1
per-player arm clamps that seat at 1, and the contract falls by one. The c = 3
`e_d2_minus` value (−30.09) is therefore a counterfactual against contract 1,
which a no-nil partnership cannot hold. The same floor attenuates the realised
−1 arm whenever a partner is already at bid 1: 699 of 4,000 boards contain such
a seat (derived from `board_cells.npz`), and on those boards the contract falls
by one or not at all. The realised underbid contrast is therefore smaller in
magnitude than the closed form for a full two-trick shift.

The forced-bid test (`test_forced_bid_arms_match_closed_form`) replays the
committed boards at level A, rebuilds every arm with `apply_bias`, and compares
both arm scores from `score_deal` with the closed form plus the bag-crossing
adjustment. It checks every c ∈ {3,5,7,9,11} and excludes the 699 clamped
board-arms; for c = 3 it asserts that no two-step underbid is realised, pinning
the counterfactual above.

### 5.1 H7 per-margin ratios

H7 is descriptive and uses exact arithmetic. For a no-nil partnership with
`c ≥ 3`, `|Δ²⁺|/|Δ²⁻|` is 1 at `m ≥ 2` and `m ≤ −3`, at least 2 at
`m ∈ {0,+1}`, and below 1 at `m ∈ {−2,−1}`. The closed forms give the exact
per-margin and per-level values:

| Margin m | c = 3 | c = 5 | c = 7 | c = 9 | c = 11 |
|---|---|---|---|---|---|
| +1 | 4.500 | 6.722 | 8.944 | 11.167 | 13.389 |
| 0 | 4.444 | 6.667 | 8.889 | 11.111 | 13.333 |
| −1 | 0.488 | 0.247 | 0.165 | 0.124 | 0.100 |
| −2 | 0.500 | 0.250 | 0.167 | 0.125 | 0.100 |
| ≥2 or ≤−3 | 1 | 1 | 1 | 1 | 1 |

Source: `src/spadescal/analysis.py::closed_form`; no estimate or interval is
involved. The realised arms do not cover Δ²⁻ at c = 3 (section 5), but H7's
decision rule is exact arithmetic, so the ratio is still defined and reported.

## 6. Mechanical cost by contract level

Population average of the exact-scorer marginal cost on every board at b = 0,
level A, per unbiased contract level; `n` is the number of boards at that level
(`contracts` in `board_cells.npz`), `n_uncrossed` counts boards where no shifted
contract crosses a bag decade, and the last column is the 95% bootstrap
interval for `e_d2_plus` within the level. Source: `mechanical_cost.csv`.

| c | n | e_d1_plus | e_d1_minus | e_d2_plus | e_d2_minus | n_uncrossed | 95% CI (e_d2_plus) |
|---|---|---|---|---|---|---|---|
| 1 | 0 | — | — | — | — | 0 | — |
| 2 | 14 | −3.64 | −12.57 | −30.41 | −21.57 | 13 | −48.11 to −11.36 |
| 3 | 133 | −13.38 | −10.86 | −46.29 | −30.09 | 95 | −53.03 to −39.37 |
| 4 | 404 | −18.54 | −8.12 | −55.31 | −25.42 | 281 | −59.94 to −50.55 |
| 5 | 799 | −27.34 | −2.78 | −71.38 | −19.75 | 561 | −75.03 to −67.70 |
| 6 | 1001 | −39.59 | +3.61 | −88.32 | −12.94 | 708 | −91.54 to −84.92 |
| 7 | 859 | −49.13 | +15.55 | −97.94 | +1.97 | 624 | −101.92 to −94.10 |
| 8 | 519 | −59.73 | +26.53 | −108.45 | +17.96 | 387 | −114.00 to −103.02 |
| 9 | 193 | −65.22 | +47.87 | −110.34 | +43.35 | 153 | −120.93 to −99.56 |
| 10 | 66 | −75.52 | +51.55 | −110.92 | +66.75 | 55 | −130.65 to −90.40 |
| 11 | 9 | −98.50 | +37.81 | −148.50 | +43.61 | 7 | −203.67 to −87.28 |
| 12 | 3 | −10.00 | +138.33 | −20.00 | +153.92 | 3 | −20.00 to −20.00 |
| 13 | 0 | — | — | — | — | 0 | — |

The per-level column mixes margins, so it is not the conditional cost; for
example at c = 6 the average Δ¹⁺ of −39.59 is dominated by the 34.1% of deals at
m = 0 (cost 130) against the 28.4% at m = 1 (gain 9). The whole-table mean is
−40.62, +9.25, −86.20 and −4.67 for the four columns (derived from
`board_cells.npz`). The c = 2 and c = 3 `e_d2_minus` entries are counterfactual
arms, not realised treatments: no no-nil partnership holds contract 0 or 1.

## 7. Variance

Balanced four-way partition (board × bias × play × rotation), 4,000 × 5 × 3 × 4
= 240,000 observations. `eta² = SS_term / SS_total`; 95% board-bootstrap CIs
with 2,000 resamples. Source: `variance.csv`.

| Term | SS | eta² | 95% CI | Share |
|---|---|---|---|---|
| bias | 561,896,491.4 | 0.47931 | 0.47111–0.48841 | 47.93% |
| deal×bias | 204,315,890.2 | 0.17429 | 0.16937–0.17897 | 17.43% |
| rotation_within_cell | 137,632,042.9 | 0.11740 | 0.11408–0.12059 | 11.74% |
| bias×play×deal | 121,234,553.2 | 0.10342 | 0.10050–0.10619 | 10.34% |
| deal | 107,168,790.6 | 0.09142 | 0.08651–0.09654 | 9.14% |
| deal×play | 35,960,682.7 | 0.03068 | 0.02826–0.03334 | 3.07% |
| bias×play | 3,230,150.0 | 0.00276 | 0.00227–0.00335 | 0.28% |
| play | 672,006.8 | 0.00057 | 0.00044–0.00073 | 0.06% |
| rotation | 183,828.8 | 0.00016 | 0.00012–0.00021 | 0.02% |

Ordering as observed: bias > deal×bias > rotation_within_cell >
bias×play×deal > deal > deal×play > bias×play > play > rotation. This is an
associational partition of this policy grid, not a causal decomposition. Bids
are computed from the cards, so bid bias is a **mediator of deal strength**:
entering bias first absorbs part of the deal signal, and the 9.1% deal row is
the residual left after that absorption, not the total contribution of the
cards. The 47.9% vs 9.1% pair is therefore an ordering-dependent partition, not
a ratio of importance, and it is not a headline. The preregistration expected
"deal ≫ bias ≥ play, deal×bias the largest interaction"; that expectation failed:
bias is first and deal fifth (D7), and that negative result stands plainly. The
`rotation_within_cell` row (11.7%) is the error stratum (all rotation × treatment
interactions, df = 179,997), not a treatment effect; the interactions and the
error stratum are not attributable to a single factor, so this decomposition
cannot separate cards from bidding. `eta²` is a share of total variance over
this grid, never of "Spades". H6 (play share ≤ 0.05) holds as a null: the play
term is 0.00057 with 95% CI 0.00044–0.00073, entirely below 0.05.

## 8. Margins and bags

Realised margins at b = 0, level A, all four rotations (16,000 board-rotations);
27-row table in `margins.csv`. Non-zero rows:

| Margin | Count | Share |
|---|---|---|
| −4 | 4 | 0.025% |
| −3 | 81 | 0.506% |
| −2 | 670 | 4.188% |
| −1 | 3,046 | 19.038% |
| 0 | 5,453 | 34.081% |
| +1 | 4,550 | 28.438% |
| +2 | 1,870 | 11.688% |
| +3 | 310 | 1.938% |
| +4 | 16 | 0.100% |

97.43% of board-rotations are within two tricks of the contract. Mean bags per
deal at b = 0 are 0.59 (A), 0.62 (B) and 0.76 (C); at b = −1 they are 2.12,
1.80 and 2.15, and at b = −2, 3.41, 2.71 and 3.38 (`cells.csv`). Underbidding
buys bags, and the 10-points-per-bag tax is part of the cost.

## 9. Nil

Descriptive only. The nil configuration is chosen at b = 0 and held across arms,
so the same 75 boards carry a nil at every play level; the rows are dependent
and the 75 are a design outcome, not a base rate. Source: `nil_realised.csv`.

| Play | Nil bids | Successes | Success | Wilson 95% CI |
|---|---|---|---|---|
| A | 75 | 24 | 32.0% | 22.5–43.2% |
| B | 75 | 31 | 41.3% | 30.9–52.6% |
| C | 75 | 38 | 50.7% | 39.6–61.7% |

`nil_curve.csv` bins all 16,000 player-deals at b = 0 by Monte-Carlo mean tricks
in 0.05-trick bins. The mean gap `EV(nil) − EV(num)` is positive through the
0.60 bin (+1.83 points) and negative in the 0.65 bin (−6.69); the nil rate is
1.00 through 0.55, 0.73 at 0.60, 0.21 at 0.65 and 0 at 0.70 and above. The
boundary in mean tricks is therefore between 0.60 and 0.65. The curve records
the mean-tricks coordinate and the gap, not the joint `p0`; the preregistered
comparison with the `p0 = 0.5` line is only partly evaluable (D6).

## 10. Robustness

Source: `robustness.csv`. Agree rules are those frozen in the preregistration.

| Check | Estimate | Agree | Detail |
|---|---|---|---|
| R1 seed split (even/odd board) | 1.000 | true | 12/12 contrasts inside the full 95% CI |
| R2 median metric | 0.917 | **false** | 11/12 bias-contrast signs unchanged |
| R3 zero bags (`g0 = 0`) | 0.000 | true | max contrast shift 0.000 on 2,120/4,000 non-crossing boards |
| R4 level-B bidding (500 boards) | 0.790 | **false** | at least one bid changed on 79.0% of boards; max headline shift 18.327 points |
| R5 never-nil (500 boards) | 0.836 | true | max contrast difference 0.836 points (< MDE 3.32) |
| R6 bid noise, K = 131,072 (40 boards) | 0.0189 | true | 3/159 player-bids changed (≤ 3%) |

Verdicts are 4 agree, 2 disagree. R4's disagreement is the material one: the
headline magnitude is conditional on the level-A bidding model. R2's single sign
flip is one of the near-zero underbid contrasts.

## 11. Stage timings and determinism

| Stage | Wall | Source |
|---|---|---|
| E1 full driver, in-loop | 174.986 s | `artifacts/manifest.json` `wall_clock_s`; `deals_summary.json` |
| E1 full process (run + summaries + robustness + figures + report) | 282 s | campaign log `campaigns/spades-bid-calibration.log` (parent workspace, outside the repo) |
| E2 smoke | 3.44 s | `artifacts/smoke/manifest.json` |
| E3 `make test` | 17.6 s | measured at the final review, 99 passed |
| E4 `make verify` | 1.4 s | measured at the Phase C gate |
| E5 `make figures` | 1.3 s | measured at the Phase C gate; PNG bytes unchanged |
| E6 `make report` | 0.4 s | measured at the Phase C gate |

The cap is 900 s for a full run and 180 s for smoke; both are met with a wide
margin (the in-loop time is 19% of the cap, the 282 s process wall 31%).
Determinism: `master_seed = 20261129`,
`SeedSequence(master_seed, spawn_key=(i,))` per board, per-board arrays
concatenated in board-index order, no global RNG. CI runs the smoke at 1 and 4
workers and compares summary hashes; `test_experiment_worker_count_invariance`
asserts the same property in-process. The split-half bid disagreement is
0.015125 (1.51%), below the preregistered 4% point threshold; its Wilson upper
bound is not committed (D11).

## 12. Deviations from the spec and preregistration

| ID | Deviation | Effect on the claim |
|---|---|---|
| D1 | `scripts/pilot_power.py` does not exist and the 300-board prereg gate was not run or recorded; `make pilot` fails | The gate was not executed and no "gate passed" claim is made. A retrospective run would not be a preregistered gate |
| D2 | Family 3 (the 3 DiD contrasts, H2) has no rows in `contrasts.csv`; no p-value or CI is committed | H2 is listed as **not tested**; the three negative point estimates are descriptive arithmetic, not a test |
| D3 | H1's predicted ordering failed: at B, `mu(0) > mu(−1)` by 2.09 (CI excludes 0); at C the sign is reversed but unresolved | H1 **not supported**; the "interior maximum below 0" is not replicated |
| D4 | H5 failed: `mu(0,C) − mu(0,A) = −6.12`, the opposite sign | Level C is worse at the unbiased contract; reported as a negative result |
| D5 | H8's per-board residual is not persisted | H8 **not evaluated**; the article compares committed contrasts descriptively |
| D6 | The nil curve records `mu_hat` and the EV gap but not the joint `p0` | H9 is evaluated in the mean-tricks dimension only, and labelled descriptive |
| D7 | The preregistered variance ordering (`deal ≫ bias`) did not replicate | The observed ordering (bias first, deal fifth) is reported as the result; H4's ≤0.10 null is rejected |
| D8 | R2 and R4 disagree with their agree rules | Reported in full; R4 makes the magnitude model-dependent |
| D9 | The c = 2 and c = 3 rows of `mechanical_cost.csv` include two-step underbids against contracts 0 and 1, which a no-nil partnership cannot hold; at c = 3 the −1 arm clamps a bid-1 seat | Read as counterfactual bounds, not realised arms; stated in sections 5 and 6 and the article |
| D10 | Root `reports/` had been built from the smoke artifacts in Phase A | Rebuilt from `artifacts/` in Phase C (`make report`); `reports/index.html` is now byte-identical to `artifacts/reports/index.html` |
| D11 | The split-half Wilson upper bound is not in the manifest | Only the 1.51% point estimate is claimed; the 4% point threshold is met |
| D12 | Variance and mechanical-cost CIs use 2,000 resamples, not 10,000 | Recorded; the intervals are wider than the headline ones, and all share CIs are far from the decision thresholds |
| D13 | `make pilot` references the missing script and cannot run | Documented; not used by any claim |

None of these changes the headline numbers; they change what may be claimed
about the preregistered gate, H2, H5, H8 and H9. H6 and H7 are now reported as
descriptive results (sections 7 and 5.1).

## 13. Traceability

| Claim | Value | Source | Command |
|---|---|---|---|
| Overbid contrast at B | −81.31 [−83.20, −79.45] | `contrasts.csv` bias 1, play B | E1 |
| Underbid contrast at B | −2.09 [−3.68, −0.48] | `contrasts.csv` bias −1, play B | E1 |
| Cell means and CIs | section 3 | `cells.csv` | E1 |
| Closed forms | section 5 | `analysis.py::closed_form`, `mechanical_cost.csv` | E1 |
| H7 ratios | section 5.1 | `analysis.py::closed_form` (exact) | — |
| Mechanical per level | section 6 | `mechanical_cost.csv` | E1 |
| Variance shares | section 7 | `variance.csv` | E1 |
| Margins | section 8 | `margins.csv` | E1 |
| Nil realised | section 9 | `nil_realised.csv` | E1 |
| Nil boundary | 0.60–0.65 mean tricks | `nil_curve.csv` bins 0.60, 0.65 | E1 |
| Robustness | section 10 | `robustness.csv` | E1 |
| n, seed, K, digest, wall | 4,000; 20261129; 8,192; `aea1aea4…`; 175.0 s | `manifest.json`, `deals_summary.json` | E1 |
| Timings | section 11 | manifest; campaign log; Phase C measurements | E1–E6 |
| Preregistration gate | not executed | `scripts/pilot_power.py` absent; no `sigma_delta` in `manifest.json` | — |
| Smoke | 24 boards, 3.44 s | `artifacts/smoke/manifest.json` | E2 |

Derived quantities not in a summary file: D(A/B/C) in section 4, the 699
boards with a partner at bid 1, the 97.43% within-two-tricks share, and the
whole-table mechanical means. Each is arithmetic on `board_cells.npz`,
`contrasts.csv` or `margins.csv`, and the test suite pins the headline values.
