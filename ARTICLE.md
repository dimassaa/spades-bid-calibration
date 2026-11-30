# The price of a wrong bid in partnership Spades

## Abstract

What does a one-step bid error cost per deal, and how does variance across a
fixed policy grid split between cards, bid and play? We duplicate 4,000 random boards across
5 per-player bid biases (−2…+2) × 3 fixed card-play policies × 4 dealer
rotations. At contract-aware play, bidding one trick too high cost 81.31 points
per deal (95% CI −83.20 to −79.45, n = 4,000 paired boards); bidding one trick
too low cost 2.09 points (−3.68 to −0.48). The asymmetry is arithmetic: at a
made contract, a two-trick increase costs 20c+20 (140 at c = 6), while a
two-trick decrease on a make costs 18. In an associational variance partition
of the same grid, with bid entered first, bid bias accounts for 47.9% of total
variance over 240,000 observations (47.1–48.8), the marginal deal term for 9.1%
(8.7–9.7) and play for 0.06% (0.04–0.07). Because bids are computed from the
cards, bid is a mediator of deal strength: its share absorbs part of the deal
signal, so 47.9% vs 9.1% is an ordering-dependent partition, not a ratio of
importance. The preregistered ordering "cards much greater than bid" nevertheless
did not replicate, and that negative result stands. Model dependence is the main
limitation: a level-B bidding model changed at least one bid on 79% of boards and
moved one bias contrast by 18.3 points.

## 1. Introduction

A Spades bid is a forecast with an asymmetric loss: a made contract earns a point
per overtrick plus a bag that may later cost ten, while a set costs ten points
per missing trick. The question has an exact answer for a given contract and
trick count, and a measured answer once play responds to the contract.

Prior work optimises bids rather than pricing errors. Cohensius et al. (2020)
train a Spades bidding agent; Ginsberg (2001) evaluates bridge bids by Monte
Carlo double-dummy play; Whitehouse et al. (2013) describe a commercial Spades
engine that searches play but rejects bid search; Keren (1987) studies human
calibration of bridge contract claims. The closest bid-versus-play split we
could verify is a non-peer-reviewed blog analysis of 252,434 bridge deals
(Vahalia and Patel, 2025), cited only as context.
None prices a one-trick bid error in Spades points or decomposes a controlled
policy grid.

This paper contributes closed forms for the marginal cost of a one- or two-trick
contract error by realised margin; a paired measurement of the total cost,
including play's response, on 4,000 duplicated boards; and a variance
decomposition whose observed ordering contradicts our preregistered expectation.

## 2. Related work

McLeod's Pagat page (updated 2026-11-27) supplies the frozen rule set and a
worked scoring example the engine reproduces exactly, including the rule that a
failed nil's tricks count as bags but not toward the partner's contract.

Cohensius et al. (2020) report a Spades bidding agent with a 13.6% nil rate and
68.8% nil success; our nil experiment is descriptive and not comparable, because
variant, deals and policy class differ. Ginsberg (2001) evaluates bridge bids by
sampling unseen hands and playing them double-dummy, the Monte Carlo idea used
here at a smaller scale. Whitehouse et al. (2013) report that a commercial mobile
Spades game rejected bid search in favour of knowledge-based play, which
motivates treating the bid as a fixed heuristic to be priced.

The economics is a newsvendor problem: Arrow, Harris and Marschak (1951) show
that asymmetric loss puts the optimal order at a quantile, not the mean; our bid
is `round(mu_hat)`, a mean rule whose errors we price and do not correct. Keren
(1987) documents miscalibration of bridge contract claims. Inference uses Wilson
(1927) intervals, McNemar (1947) paired tests, Efron (1979) bootstrap and Holm
(1979) multiplicity; Shapley (1953) and Grömping (2006) define and implement the
separate attribution. That blog estimate is preliminary and marks the absence
of a peer-reviewed Spades analogue.

## 3. Rules and model

The variant is `PAGAT-BASIC-4P-2026`, frozen before the campaign. Four players in
fixed partnerships, one 52-card pack, spades trump. Bidding is one integer 0–13
clockwise, no pass or revision; 0 is nil, 1–13 numeric, and the contract is the
sum of numeric bids. Play follows suit if able; the highest spade wins, else the
highest card of the suit led. Spades may not be led until broken unless the hand
is all spades. With contract `c` and non-nil tricks `T`, `T >= c` gives
`10c + (T-c)` and `T-c` bags, `T < c` gives `-10c`. Nil is +100 at zero tricks
and −100 otherwise; a failed nil's tricks count as bags but not toward the
partner's contract. Bags cost `100*floor((g0+g)/10)`.

Table 1 lists the choices that move bid-error costs. **Double nil is forbidden by
rule**: at most one partner may bid nil, the other must bid at least 1, and the
scorer raises `RuleError` on a constructed double nil — a declared variant, not
a bug. Blind nil, 10-for-200, Boston and full-game scoring are excluded; the nil
value is ±100.

| Choice | Alternative | Frozen here | Why it matters |
|---|---|---|---|
| Spade lead before break | Allowed in many implementations | Forbidden except all-spade hand | Raises the value of spade length |
| Failed nil's tricks | Count toward partner's contract | Count only as bags | Would roughly halve the cost of a failed nil |
| Overtrick / set | −1 per overtrick; 10×shortfall | +1; −10×bid | Flips the sign of the underbid asymmetry |

*Table 1. Rule choices that move bid-error costs.*

Card play is deterministic and seed-blind. Level A (`GRD`) is contract-blind:
lowest card of the longest side suit on lead, cheapest winning card when an
opponent wins, otherwise cheapest legal card. Level B (`RBP`) tracks the
contract and ruffs when void and short. Level C (`SRCH`) tries each legal card,
completes the trick with level-B play, and evaluates the score using sure
winners, ignoring ruffs and promotion. None is claimed to be strong.

Each player bids from their own hand: draw `K_bid = 8,192` layouts of the 39
unseen cards, play them under level A with the bidder leading, take the mean
tricks `mu_hat`, and bid `clamp(round(mu_hat), 1, 13)`. Nil is chosen once per
board at bias 0 by comparing expected nil and numeric scores on the same samples;
if both prefer nil, the larger gain wins and the loser bids numeric. Bias is
applied to each numeric NS seat independently, so the contract moves by 2b when
both are numeric and by b when one is nil. The bidding Monte Carlo always uses
level A; the level of the unbiased cell is a modelling choice, while paired
contrasts are protected by within-board comparison.

## 4. Method

The unit is one board: a shuffle dealt 13/4, with bags `g0` drawn uniformly from
0–9 per partnership and held across all cells. Every board is replayed in all
15 cells and, within each cell, from all four dealer positions. Rotation changes
only the first leader, and the four values are averaged before any contrast, so
first-lead advantage is removed. All contrasts are paired within board. The
sample is 4,000 boards and 240,000 cell-observations.

The primary estimands are `mu(b,p)`, the bias contrast `Delta(b,p) = mu(b,p) -
mu(0,p)`, and the share `eta^2` of total variance in the balanced four-way
partition (board × bias × play × rotation). Level B is the headline because
preregistered H1 names it, not because of the results. A
one-step per-partner bias shifts the contract by two, so `Delta(+1,B)` prices a
two-trick increase and `Delta(-1,B)` a decrease, except on the 75 boards with a
nil, where the shift is one trick.

Sample size was fixed in advance. Pilot board-level standard deviations for
paired bias deltas were 35.8, 44.4, 47.9 and 60.0 points. With a 1.25 safety
factor for un-piloted play levels, `sigma_plan = 75`; targeting 5 points gives
`n = (2.802*75/5)^2 = 1,767`, rounded to 4,000. Then SE = 1.19, half-width
2.32, MDE₈₀ = 3.32. The underbid estimate is near the design's resolution and is
reported with its interval.

Intervals are percentile bootstraps over boards, resampling whole board vectors
so all 15 cells stay paired; 10,000 resamples (2,000 for variance and
mechanical-cost bands). Proportions use Wilson intervals. The 12 bias
contrasts form Family 1 with Holm adjustment at alpha = 0.05; the 3 play
contrasts at bias 0 form Family 2; the 3 difference-in-differences contrasts form
Family 3, dependent and secondary. H3, H4, H6, H7, H8 and H9 are descriptive.
The preregistration was committed as `5166321` before the campaign.

The bid-precision gate was fixed in advance: split each seat's 8,192 draws into
halves, recompute the rounded bid, and require disagreement at most 4% with a
Wilson upper bound at most 5%. Measured split-half disagreement is 1.51%
(manifest), below the 4% point threshold; the Wilson upper bound itself is not
persisted, an audit gap.

## 5. Results

Table 2 gives 15 cell means. Under level B, the unbiased cell scores 28.11
points per deal (95% CI 26.67–29.54); one trick high scores −53.21 (−54.78 to
−51.64); one trick low scores 26.02 (24.83–27.22). H1 predicted
`mu(+1) < mu(0) < mu(-1)`, an interior maximum below zero. The first holds, the
second does not: at B the maximum is at bias 0 and the −1 contrast is
−2.09 (−3.68 to −0.48). At A it is −1.38 (−3.28 to 0.58); at C, +1.48 (−0.33 to
3.25). H1 is not supported. The pilot's interior maximum did not replicate: the
calibrated bid is at or near the best of the five biases, with a possible small
gain from one trick low under C that the interval does not resolve.

| Bias | A | B | C |
|---|---|---|---|
| −2 | −0.68 [−2.12, 0.81] | 5.64 [4.29, 6.98] | −0.97 [−2.38, 0.45] |
| −1 | 23.51 [22.21, 24.83] | 26.02 [24.83, 27.22] | 20.25 [18.98, 21.56] |
| 0 | 24.89 [23.37, 26.41] | 28.11 [26.67, 29.54] | 18.77 [17.10, 20.42] |
| +1 | −61.02 [−62.51, −59.50] | −53.21 [−54.78, −51.64] | −44.15 [−46.12, −42.15] |
| +2 | −101.54 [−102.11, −100.97] | −100.97 [−101.59, −100.36] | −97.09 [−98.08, −96.07] |

*Table 2. Mean NS points per deal [95% paired-bootstrap CI], n = 4,000 boards
per cell, averaged over four dealer rotations. Bias applies to each numeric NS
seat independently; A is contract-blind, B contract-aware, C one-ply search.*

![Bias × play heatmap](artifacts/figures/fig_bias_play_heatmap.png)

*Figure 1. The full 5 × 3 table; annotation is the cell mean with its 95%
interval half-width. n = 4,000 boards per cell, points per deal.*

H2 is not tested. Its three difference-in-differences values are arithmetic on
the Family-1 contrasts,
`D(p) = [mu(+1,p)-mu(0,p)] - [mu(0,p)-mu(-1,p)]`: D(A) = −84.53, D(B) = −79.22,
D(C) = −64.40, all negative. No Family-3 p-value or interval was persisted, so
they carry no decision. H5 predicted `mu(0,C) > mu(0,A)`; the
point estimate is −6.12, the opposite sign. H3 (bid share > 0.05) holds at
0.4793; H4's null (bid share at most 0.10) is rejected, since 0.4711–0.4884 lies
entirely above 0.10.

Exact costs explain the shape. For a no-nil partnership with contract `c`,
tricks `T`, margin `m = T-c` and no bag crossing:

| Margin m | Δ¹⁺ | Δ¹⁻ | Δ²⁺ | Δ²⁻ |
|---|---|---|---|---|
| m ≥ 2 | +9 | −9 | +18 | −18 |
| m = 1 | +9 | −9 | −(20c+21) | −18 |
| m = 0 | −(20c+10) | −9 | −(20c+20) | −18 |
| m = −1 | −10 | +(20c−10) | −20 | +(20c−19) |
| m = −2 | −10 | +10 | −20 | +(20c−20) |
| m ≤ −3 | −10 | +10 | −20 | +20 |

*Table 3. Exact marginal cost in points, before the bag term. At c = 6, a
two-step overbid of a made contract costs 140; a two-step underbid that converts
a set into a make gains 100.*

The forms are exact for `c-2 >= 1` (levels 3 and above) with no bag decade
crossed; the bag adjustment is
`100*(floor((g0+g)/10) - floor((g0+g')/10))` for shifted bag count `g'`. Realised
contracts run 2 to 12; levels 1 and 13 do not occur. The per-level table includes
a c = 2 two-step underbid against contract 0, which the rule forbids, so it is a
bound; on the one-bid floor the contract does not fall by two.

![Cost of error by contract level](artifacts/figures/fig_cost_of_error.png)

*Figure 2. Mechanical cost of one- and two-step over- and underbids by unbiased
contract level, from the exact scorer on every board at bias 0, level A. n =
4,000 boards; points per deal; band is the 95% bootstrap interval for the
two-step overbid.*

![Per-deal cost of one-step errors](artifacts/figures/fig_error_cost_spikes.png)

*Figure 3. Per-deal cost of +1 and −1 at level A, n = 4,000 boards. The mass at
zero and the −130 spike when a made contract is lost are the finding; the mean
hides both.*

![Bag tax](artifacts/figures/fig_bag_tax.png)

*Figure 4. Bags per deal and the induced 10-points-per-bag tax by bias, level B,
n = 4,000 boards. Underbidding buys bags: 1.80 per deal at bias −1, 0.62 at
bias 0.*

The variance ordering is bid bias 47.9% > deal×bias 17.4% > rotation error 11.7%
> bias×play×deal 10.3% > cards 9.1% > deal×play 3.1% > bias×play 0.28% > play
0.06% > rotation 0.02%. This is an associational partition with bid entered
first: bid absorbs deal strength, so 9.1% is a residual, not a ratio of
importance. The preregistered expectation "deal much greater than bias" failed:
bias is the largest term, cards fifth, and that negative result stands. The
shares are `SS_term/SS_total` over the 240,000 observations, not a predictive R²
and not a share of Spades.

| Term | eta² | 95% CI |
|---|---|---|
| bias | 0.4793 | 0.4711–0.4884 |
| deal×bias | 0.1743 | 0.1694–0.1790 |
| rotation_within_cell | 0.1174 | 0.1141–0.1206 |
| bias×play×deal | 0.1034 | 0.1005–0.1062 |
| deal | 0.0914 | 0.0865–0.0965 |
| deal×play | 0.0307 | 0.0283–0.0333 |
| bias×play | 0.0028 | 0.0023–0.0034 |
| play | 0.0006 | 0.0004–0.0007 |
| rotation | 0.0002 | 0.0001–0.0002 |

*Table 4. Balanced four-way variance partition, 4,000 × 5 × 3 × 4 = 240,000
observations. Board-bootstrap 95% CIs. eta² is a share of total variance over
this grid, not of Spades.*

![Variance decomposition](artifacts/figures/fig_variance_decomposition.png)

*Figure 5. Share of total variance over the 4,000 × 15 × 4 observations, with
95% board-bootstrap whiskers.*

The nil analysis is descriptive. The policy chose nil on 75 of 4,000 boards
(1.9%), the same boards at every play level, fixed at bias 0. At A, 24 of 75 nils succeeded (32.0%, Wilson 22.5–43.2); at B, 31
(41.3%, 30.9–52.6); at C, 38 (50.7%, 39.6–61.7). These are design outcomes, not
a Spades base rate; shared hands make the rows dependent. H9 asked
whether the nil boundary lies below `p0 = 0.5` for low-mean hands. The expected
gain from nil falls from +1.83 points in the 0.60 mean-tricks bin to −6.69 in
the 0.65 bin, and the nil rate falls from 1.00 at 0.55 through 0.73 at 0.60 and
0.21 at 0.65 to 0 at 0.70 and above. The boundary in mean tricks is 0.60–0.65; the joint `(mu, p0)`
boundary is not persisted, so the 0.5 comparison is only partly evaluable.

![Nil expected value curve](artifacts/figures/fig_nil_ev_curve.png)

*Figure 6. Expected gain from nil over the best numeric bid against
Monte-Carlo mean tricks, all 16,000 player-deals at bias 0, binned at 0.05
tricks; whiskers are 95% normal intervals of the binned mean.*

## 6. Play response

Contract-aware play responds to a wrong bid; contract-blind play cannot. At A
the +1 contrast is −85.91 (−87.75 to −84.03); at B −81.31 (−83.20 to −79.45); at
C −62.92 (−65.09 to −60.70). Relative to A, B recovers 4.60 points and C 22.99 of
the overbid cost. Underbid contrasts are −1.38 (A), −2.09 (B) and +1.48 (C), all
near zero and only B excluding zero; underbidding was never expensive enough for
play response to matter much. H8's residual (realised contrast minus mechanical
cost) is not persisted per board, so H8 is not tested.

![Play response](artifacts/figures/fig_play_response.png)

*Figure 7. Mechanical versus realised cost of the overbid at each play level,
points per deal, n = 4,000 boards.*

## 7. Robustness

Six checks were fixed in advance; four agree and two disagree.

| Check | Result | Verdict |
|---|---|---|
| R1 independent seed split | 12/12 contrasts inside the full 95% CI | agree |
| R2 median metric | 11/12 bias-contrast signs unchanged | disagree |
| R3 zero bags | max shift 0.000 on 2,120 non-crossing boards | agree |
| R4 level-B bidding | 500 boards, 79.0% of boards change a bid; max shift 18.33 points | disagree |
| R5 never-nil arm | max contrast difference 0.836 over 500 boards | agree |
| R6 bid noise at K = 131,072 | 3/159 player-bids change (1.89%) | agree |

*Table 5. Preregistered robustness battery. Agree rules are in the
preregistration; a disagreement is reported, not suppressed.*

R1, R3, R5 and R6 support the paired design. R2 flips one near-zero underbid
sign, a resolution issue. R4 is serious: re-bidding 500 boards with a
level-B Monte Carlo changes at least one bid on 79% of boards and moves the largest of the twelve
bias contrasts by 18.33 points, over five times the planned MDE of 3.32. The
level-A bidding model is a first-order assumption for the magnitude; the sign
survives, the number does not.

## 8. Threats to validity

The strongest objection is that the study prices errors of a weak policy, not
bidding skill. The bias axis is a parameter we set, not a measure of how well a
player bids. A reader may not infer that 47.9% of Spades variance is bidding,
that the calibrated bid is optimal, or that a real partnership would lose 81
points per deal by bidding one trick high.

Second, the bidding Monte Carlo uses level-A play. A stronger simulated player
wins more tricks and bids higher, so the unbiased cell is biased downward under
B and C. Paired contrasts are protected by within-board comparison, but
the interaction between bid level and play policy is not, and R4 shows the
magnitude moves by 18 points under a level-B bidder.

Third, bids are simultaneous: no bidder sees a partner's bid, so bidding order
carries no information. Fourth, bags are an inherited
per-deal count, not an endogenous state; where `g0+g` straddles a multiple of
10, a paired contrast moves by exactly 100 points. About half the boards cross a
bag threshold, and per-deal cell SDs reach 63 points. Deals are i.i.d.

Fifth, one declared rule set. The asymmetry depends on +1 overtricks and a
−10-per-trick set; other rules change its size and, for −1 overtricks, its sign.
The nil analysis is descriptive on 75 hands. Contracts 2–12 leave the c = 2
two-step underbid as a counterfactual; H2 and H8 were not tested because their
statistics were not persisted, so neither carries a decision.

## 9. Reproducibility

The campaign command `python -m spadescal.cli run --full --workers 12 --out
artifacts` is wrapped by `make full`. The manifest records master seed 20261129,
`K_bid = 8,192`, 10,000 bootstrap resamples, Python 3.12.14, NumPy 2.5.5, source
hash `58d9c2…`, preregistration commit `5166321…`, and config digest
`aea1aea4…`. Wall time was 175.0 s inside the driver on 12 cores. The smoke
path (24 boards, `K_bid = 2,048`) runs in 3.4 s and is never reported.
`make verify`
recomputes cell means, contrasts, variance shares and mechanical costs from the
committed board table without the plotting path and exits zero. CI compares
1-worker and 4-worker smoke summary hashes.

## 10. Conclusion

Within a 15-cell heuristic policy grid on 4,000 duplicated boards, a one-trick
per-partner overbid costs about 81 points per deal at contract-aware play and a
one-trick underbid about 2. The asymmetry is a property of the scoring rule: at
a made contract, a two-step increase costs 20c+20 (140 at c = 6), while a
two-step decrease costs 18 or, at m = −2, gains 20c−20. In the associational
partition, bid bias is the largest term (47.9%) and the marginal deal term
fifth (9.1%), but bid is entered first as a mediator of the cards, so the pair
is not a ratio of importance. The preregistered "deal much greater than bias"
ordering failed; that negative result stands and is about this grid, not Spades.
What is established is the arithmetic, the paired
magnitude under a declared bidding model, and the shape of the response to play.
What is not established is optimality, bidding skill, a base rate for nil, or
any share of Spades attributable to bidding. The first-order open problem is the
bidding model: a level-B re-bid moves a bias contrast by 18 points, so the next
experiment should vary the bidder, not the rule.

## References

All 13 sources are listed with DOIs, fetch dates and verification status in
`docs/references.md`; each was re-checked on 2026-11-30. Reference 13 (Vahalia
and Patel, 2025) is non-peer-reviewed and preliminary and is used only as an
observational bridge comparison.
