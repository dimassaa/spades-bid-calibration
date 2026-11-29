# Improvements

Deferred minors, tracked and never gitignored. Owner decides priority.

1. **R4 alternative bidding model.** Level B needs a contract; R4 reuses the
   realised b=0 partnership contracts. A per-board re-solved alternative
   contract would be more faithful, at roughly one extra grid replay per
   board. Cost today: R4 may overstate the disagreement rate.
2. **Variance and mechanical-cost CIs use 2,000 resamples**, capped for cost,
   while headline tables use 10,000. The cap is recorded in code; a full-run
   option could lift it.
3. **Nil success uses rotation 0** at b = 0. A rotation-averaged success
   definition would use all four deals; the current choice is documented.
4. **`margins.csv` is 27 rows for m = -13..13**, summed over rotations. The
   spec says "27 rows" without fixing the margin grid; this is the natural
   reading but should be confirmed in Phase C.
5. **`board_cells.npz` is an extra committed summary.** Without it the verifier
   could only compare summaries with themselves. It is a derived table, not a
   raw log, and its SHA-256 is in the manifest.
6. **The smoke report is generated twice** (inside `artifacts/smoke/reports`
   and at the repository root `reports/`). Phase C may keep only one.
7. **Root `reports/` is built from the smoke artifacts in Phase A.** It must be
   rebuilt from the full artifacts before publication.
8. **`test_headline_numbers_in_article` skips while the article contains
   placeholders.** Phase C must remove the skip by filling real values, and the
   test then checks that the headline numbers appear in a committed summary.
9. **Spec §9.4 bag-crossing sign.** The parenthetical adjustment has the
   opposite sign to the scorer; the code and tests use the scorer-consistent
   sign. This needs a spec erratum rather than a code change.
10. **Browser self-check evidence** is currently a Node v26.13.0 run (20/20,
    identical integer counts). A dated manual browser entry is still owed for
    the manifest before publication.
