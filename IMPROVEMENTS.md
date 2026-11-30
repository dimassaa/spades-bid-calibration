# Improvements

Deferred minors, tracked and never gitignored. Owner decides priority.
Items 6–9 were resolved in Phase C; the rest remain open.

1. **R4 alternative bidding model.** Level B needs a contract; R4 reuses the
   realised b=0 partnership contracts. A per-board re-solved alternative
   contract would be more faithful, at roughly one extra grid replay per board.
   Cost today: R4 may overstate the disagreement rate. R4 disagrees with its
   agree rule, and the docs say so; this is the largest open modelling issue.
2. **Variance and mechanical-cost CIs use 2,000 resamples**, capped for cost,
   while headline tables use 10,000. The cap is recorded in code and
   `docs/results.md`; a full-run option could lift it.
3. **Nil success uses rotation 0** at b = 0. A rotation-averaged success
   definition would use all four deals; the current choice is documented.
4. **`margins.csv` is 27 rows for m = −13..13**, summed over rotations. Phase C
   confirmed this reading in `docs/results.md`.
5. **`board_cells.npz` is an extra committed summary.** Without it the verifier
   could only compare summaries with themselves. It is a derived table, not a
   raw log, and its SHA-256 is in the manifest.
6. ~~The smoke report is generated twice.~~ **Resolved in Phase C**: the root
   `reports/` is rebuilt from `artifacts/` and is byte-identical to
   `artifacts/reports/`; the smoke copies stay under `artifacts/smoke/`.
7. ~~Root `reports/` is built from the smoke artifacts.~~ **Resolved in Phase
   C**: `make report` rebuilt it from the full campaign (`Mode: full`,
   n = 4,000), and the docs test checks the referenced figures exist.
8. ~~`test_headline_numbers_in_article` skips while the article contains
   placeholders.~~ **Resolved in Phase C**: placeholders removed; the docs test
   now fails on `{{`/`}}`, `TODO`/`TBD`, a missing figure, a missing headline
   anchor, and an out-of-range article length. `test_headline.py` also pins the
   committed campaign values with explicit tolerances.
9. ~~Spec §9.4 bag-crossing sign.~~ **Resolved at the spec level** by the
   Phase A erratum; code, tests and `docs/method.md` use the scorer-consistent
   sign (`100*(floor((g0+g)/10) − floor((g0+g')/10))`).
10. **Preregistration gate not executed.** `scripts/pilot_power.py` does not
    exist (and `make pilot` references it), so the 300-board `sigma_delta` gate
    has no output and no manifest field. Implement the script, run the gate,
    and record `sigma_delta` before any future campaign. Recorded as D1 in
    `docs/results.md`; no gate-passed claim is made.
11. **Family 3 is not persisted.** The three DiD contrasts (H2) have no rows in
    `contrasts.csv` and no committed p-values or intervals. Persist them, with
    their dependence on Family 1, so H2's decision rule can be evaluated from
    artifacts in a future campaign. H2 is currently listed as not tested (D2).
12. **H8 residuals are not persisted.** The forced-bid residual
    `mu(b,p) − mu(0,p) − E[S(c+Δc,T) − S(c,T)]` is not written per board, so H8
    is undecided (D5). Persist the residual and its interval.
13. **Split-half Wilson upper bound is not persisted.** The manifest records
    only the 1.51% point disagreement, not the interval required by the gate
    (D11).
14. **Joint nil boundary `(mu_hat, p0)` is not persisted.** `nil_curve.csv`
    records the mean-tricks coordinate and the EV gap, so H9's `p0 = 0.5`
    comparison cannot be evaluated (D6). Add the `p0` bins.
15. **`mechanical_cost.csv` c = 2 and c = 3 two-step underbids** are
    counterfactuals: contract 0 is forbidden, and at c = 3 the −1 arm clamps a
    bid-1 seat. They are flagged in the article, `docs/results.md` and D9, but
    the CSV still prints them as ordinary measured rows. Mark them empty or add
    a counterfactual flag in code in a future campaign.
16. **Figure 4 has no bag interval.** The reviewer asked for a 95% CI label,
    but `cells.csv` records only mean bags; no per-bag interval is committed.
    Adding one would need a bag bootstrap in the campaign. The caption now says
    "no interval is shown", which is true. Do not relabel it as a CI.
17. **Duplicate reports and tracked size.** `reports/index.html` and
    `artifacts/reports/index.html` are byte-identical (852,734 B each), and
    `artifacts/smoke/reports/` adds 836,892 B. Tracked artifacts total 5.34 MB.
    The standards' 5 MB cap is written for cached tables, and
    `board_cells.npz` is 1.08 MB with a manifest checksum, so this is not
    treated as a violation. Keep the root report and one smoke summary set in a
    future cleanup; do not delete `artifacts/reports/` until the reproduction
    docs stop listing it as an E1 output.
18. **`test_prereg_commit_in_history` skips on a shallow clone.** The content
    hash is still checked there, and CI uses `fetch-depth: 0`; a local
    `git clone --depth 1` therefore reports one skip rather than a false
    mismatch. Fetch full history to exercise the ancestry check.
