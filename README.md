# spades-bid-calibration

What: in four-player partnership Spades, what does a one-step bid error by each
partner cost per deal, and how much of the points-per-deal variation across a
fixed 15-cell policy grid is attributable to cards, bid, and play?

Headline: {{HEADLINE}}

The study prices a wrong bid rather than optimising one. Three fixed card-play
policies (contract-blind, contract-aware, one-ply search) are crossed with five
per-seat bid biases on the same duplicated boards; the exact scoring rule gives
a closed-form marginal cost per realised margin, and the measured total also
includes play's response to the contract. The variance share is defined over
the `n x 15 x 4` observations of this policy class, never as a share of Spades.

## Reproduce

```sh
make setup      # uv venv --python 3.12, install numpy/pytest/matplotlib
make test       # pytest
make smoke      # 24 boards, 1 core, artifacts/smoke/, <= 3 min
make full       # 4,000 boards, 12 workers, artifacts/
make verify     # recompute headline from committed summaries
make report     # figures + self-contained HTML report
```

`make reproduce` runs the full campaign, verification and report. The full run
is deterministic: seeds flow from `SeedSequence(20261129)` with one child per
board, and the CI smoke compares 1-worker and 4-worker summary hashes.

## Artifacts

`artifacts/manifest.json` (config digest, seeds, versions, commands, timings),
`artifacts/summaries/*.csv|json`, `artifacts/figures/*.png`,
`reports/index.html` and `reports/hand_explorer.html` (the bid advisor, with 20
golden hands and a self-check). See `docs/method.md` for rules and modeling
choices, `docs/preregistration.md` for hypotheses and decision rules, and
`docs/results.md` for the full numbers.

## Limitations

{{LIMITATIONS}}

The variance decomposition is conditional on this 15-cell policy grid and these
deals. It does not identify "the share of Spades that is bidding", and no claim
of optimal play is made: the scope is the heuristic policy class. The bidding
Monte Carlo uses level-A play for all cells (paired contrasts are unaffected;
the level of the b = 0 cell is), bags are an inherited per-deal count rather
than an endogenous game state, and deals are i.i.d. See
`docs/method.md` section 5 for the cost of each simplification.

## License

MIT, DimAss, 2026. See `LICENSE` and `CITATION.cff`.
