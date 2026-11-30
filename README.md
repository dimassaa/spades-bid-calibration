# spades-bid-calibration

**Price of a one-step bid error in four-player partnership Spades.**

**Question.** What does a one-step error in each partner's own bid cost per
deal, and how does score variance across a fixed 15-cell heuristic policy grid
split between cards, bid, and play?

**Headline.** Across 4,000 duplicated boards, asking both partners to bid one
trick higher than the calibrated policy cost **81.31 points per deal** at
contract-aware play (mean contrast −81.31, 95% CI −83.20 to −79.45, n = 4,000
paired boards), while asking both to bid one trick lower cost **2.09 points**
(95% CI −3.68 to −0.48). This paired contrast is the primary result and does not
depend on any variance decomposition.

**Variance, demoted.** In an associational partition of the same fixed 15-cell
grid, bid bias is the largest term at **47.9%** (95% CI 47.1–48.8) of total
score variance over 240,000 observations, deal×bias is 17.4%, the rotation error
stratum is 11.7%, and the marginal deal term is fifth at **9.1%** (8.7–9.7);
play is **0.06%** (0.04–0.07). Bids are computed from the cards, so bid bias is a
**mediator of deal strength**: entering bias first absorbs part of the deal
signal, and 9.1% is the deal residual left after that absorption. The 47.9% vs
9.1% pair is an ordering-dependent partition, not a ratio of causal importance,
and it is not the headline. The preregistered ordering "deal ≫ bias" did not
replicate — bias is first and deal fifth — and that negative result stands
(D7).

## What this is, and what it is not

This is a pricing exercise on a declared rule variant (`PAGAT-BASIC-4P-2026`).
The design is 4,000 random boards × 5 per-player bid biases (−2…+2) × 3 fixed
card-play policies (contract-blind A, contract-aware B, one-ply search C) × 4
dealer rotations. Each numeric NS seat is shifted independently by the bias, so
the partnership contract moves by two tricks when both partners are numeric and
by one when one partner is nil. The same board is replayed in every cell, which
is what makes the contrasts paired.

Two consequences are part of the declared design, not defects. **Double nil is
forbidden by rule**: at most one partner may bid nil, the other must bid at
least one, and the scorer raises `RuleError` on a constructed double nil. **Nil
is decided once per board and held across arms**, so the bias contrasts condition
on that configuration.

The variance shares are shares of total variance (`eta^2`) over the
`n x 15 x 4` observations of *this policy grid*, in this order: bid bias 47.9% >
deal×bias 17.4% > rotation error 11.7% > bias×play×deal 10.3% > deal 9.1% >
deal×play 3.1% > bias×play 0.28% > play 0.06% > rotation 0.02%. Bid is entered
first and is a mediator of the cards; the deal row is the residual after that
entry, and the interactions plus the rotation error stratum are not attributable
to a single factor. The decomposition therefore cannot separate cards from
bidding. These shares are not a predictive R² and they are **not** "the share of
Spades that is bidding". No claim of optimal play, equilibrium, or bidding skill
is made: the bias axis is a policy parameter on a 15-cell heuristic grid.

## Results

| Estimand (level B) | Estimate | 95% CI | n |
|---|---|---|---|
| One-step per-partner overbid, Δ(+1,B) | −81.31 points/deal | −83.20 to −79.45 | 4,000 boards |
| One-step per-partner underbid, Δ(−1,B) | −2.09 points/deal | −3.68 to −0.48 | 4,000 boards |

Associational variance partition of this grid, not a causal decomposition (see
the mediation note above and `docs/results.md` section 7):

| Term | eta² | 95% CI | n |
|---|---|---|---|
| Bid bias | 0.4793 | 0.4711–0.4884 | 240,000 obs |
| Marginal deal (residual after bid) | 0.0914 | 0.0865–0.0965 | 240,000 obs |
| Play | 0.000573 | 0.000441–0.000729 | 240,000 obs |

The asymmetry is in the scoring rule: at a contract that is exactly made, a
two-trick contract increase costs `20c+20` (140 points at `c=6`), while a
two-trick decrease on a make costs 18. See `docs/results.md` for the closed
forms, the contract levels they cover, and the per-level mechanical table.

Robustness: 4 of 6 preregistered checks agree. R1 seed split (12/12 contrasts
inside the full CI), R3 zero bags, R5 never-nil and R6 bid noise (3/159
player-bids changed at `K=131072`) agree. R2 median metric disagrees (11/12
signs unchanged) and R4 level-B bidding disagrees (79% of boards change at least one bid;
the largest bias contrast moves 18.3 points). The headline is therefore
conditional on the level-A bidding model; the sign is stable, the magnitude is
not.

## Reproduce

```sh
make setup      # uv venv --python 3.12; install numpy, pytest, matplotlib
make test       # pytest, about 16 s
make smoke      # 24 boards, 1 core, artifacts/smoke/, about 3.4 s
make full       # 4,000 boards, 12 workers, artifacts/, about 175 s in-loop
make verify     # recompute the headline from committed summaries, about 1 s
make report     # rebuild reports/index.html from artifacts/, under 1 s
```

`make full` is the campaign that produced the committed artifacts: master seed
20261129, `K_bid = 8,192`, 10,000 bootstrap resamples, 12 workers, 175.0 s
measured inside the driver. `make reproduce` runs full, verify, figures and
report. The run is deterministic: seeds flow from `SeedSequence(20261129)` with
one spawned child per board, and CI compares 1-worker and 4-worker smoke summary
hashes.

Artifacts: `artifacts/manifest.json` (config digest, seeds, versions, commands,
timings), `artifacts/summaries/*.csv|json` (cells, contrasts, mechanical cost,
margins, variance, nil curve, nil realised, robustness, board table),
`artifacts/figures/*.png` (seven 300 dpi figures), `reports/index.html`
(self-contained static report) and `reports/hand_explorer.html` (bid advisor
with a 20-hand engine equivalence check). The full experiment, seeds, commands,
wall times and output files are listed in `docs/results.md`.

## Limitations

1. **This is a heuristic policy grid, not optimal Spades.** Three fixed
   policies and five forced bid shifts say nothing about equilibrium play, and
   the bid-bias share is not a decomposition of Spades.
2. **The bidding model drives the magnitude.** Bids are simulated with level-A
   play for every cell. Re-bidding 500 boards with level-B play changed at least one bid on 79% of
   boards and moved a bias contrast by 18.3 points, over five times the
   planned MDE, so the 81-point overbid cost is model-dependent even though its
   sign is not.
3. **Single deals, inherited bags, descriptive nil.** Deals are i.i.d., bags are
   a per-deal count `g0 ~ U{0..9}` rather than an endogenous game state, and the
   nil analysis rests on 75 realised nil bids (1.9% of boards). Those 75 are a
   design outcome, not a Spades base rate; the nil table is descriptive with
   Wilson intervals.
4. **Preregistration gate not executed.** `scripts/pilot_power.py` is absent
   from the repository and `make pilot` fails, so the 300-board `sigma_delta`
   gate has no output and no manifest field. It is not run retrospectively: after
   the campaign is analysed, a gate computed now would not be preregistered. No
   "gate passed" claim is made.

## Links

- [ARTICLE.md](ARTICLE.md) — the 2,500–3,500 word mini-paper.
- [docs/preregistration.md](docs/preregistration.md) — hypotheses, decision
  rules, MDE, stopping rule, committed before the campaign.
- [docs/method.md](docs/method.md) — rules, policies, and every simplification
  with its cost if wrong.
- [docs/results.md](docs/results.md) — every experiment, command, seed, n, wall
  time, output file, full tables, deviations and traceability.
- [docs/references.md](docs/references.md) — 13 verified references.
- [reports/index.html](reports/index.html) — static report.
- [LICENSE](LICENSE) — MIT, DimAss, 2026.
