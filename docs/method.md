# Method — rules, model, and every modeling choice

This file records the frozen rule set, the three play policies, the bidding
Monte Carlo, the experimental design, and every simplification with the cost if
it is wrong. Where the code makes a choice the spec left implicit, the choice is
stated here and reported as a deviation.

## 1. Frozen rule set (`PAGAT-BASIC-4P-2026`)

Four players, fixed partnerships opposite: `0=N, 1=E, 2=S, 3=W`, `NS={0,2}`,
`EW={1,3}`, clockwise. One 52-card pack; `suit in {0=C,1=D,2=H,3=S}`,
`rank in 0..12` (0 deuce, 12 ace), `card_id = 13*suit + rank`.

- Deal: one uniform shuffle per board; 13 cards to each seat in N,E,S,W order
  for reproducibility. The dealer rotation in the design changes only the first
  leader, exactly as specified; it does not change the deal. Cost if wrong: the
  first-lead effect is the rotation main effect, which is reported separately.
- Bidding: one integer 0-13 per seat, no pass or revision. 0 is nil; the
  contract is the sum of numeric bids, nil adding nothing. Double nil is
  forbidden; the partner of a nil bidder bids at least 1.
- Play: leader may not lead a spade unless holding only spades; spades break
  once any spade is played and then may be led. Follow suit if able, otherwise
  any card. Highest spade wins, else highest card of the led suit.
- Scoring: with contract `c` and non-nil tricks `T`, `T >= c` gives
  `10c + (T-c)` and `T-c` bags; `T < c` gives `-10c`. Nil is +100 at zero tricks
  and -100 otherwise. A failed nil's tricks do not count toward the partner's
  contract but do count as bags. Bags: `penalty = 100*floor((g0+g)/10)`,
  `bags_after = (g0+g) mod 10`.
- No game end, 500 target, Boston, blind nil or double nil.

Engine guard: `score_deal` raises `RuleError` (a `ValueError` subclass) for two
nil seats in one partnership, a bid outside 0-13, a nil seat with a numeric bid,
or trick counts that do not sum to 13.

## 2. Play policies

**A (GRD, contract-blind).** Lead the lowest card of the longest side suit
(ties: lowest suit), or the lowest spade when there is no side suit; a spade is
never led while a side suit exists. Follow suit; if an opponent is winning and a
legal card wins the trick, play the cheapest such card. A void seat ruffs with
its cheapest winning spade when an opponent is winning, otherwise discards its
cheapest card. (The spec's follow sentence applies the winning-card check before
the void-discard clause; the hand-scored deals only reproduce under that
reading, and the per-seat `mu_hat` values confirm it.)

**B (RBP, contract-aware).** Tracks spades broken, tricks won and
`need = max(0, c_own - partnership_tricks)`, counting the current trick when the
partnership is winning. The lead and follow ladders are implemented exactly as
SPEC 3.2, including the ruff branch before the cheapest-winner branch. A nil
bidder's own account is contract 0; `need` uses the numeric partnership
contract.

**C (SRCH, one-ply points search).** For each legal card: play it, complete the
trick with level-B play, and evaluate
`V = S(c_own, min(13, tricks_own + SW_own), g0_own) - S(c_opp, min(13, tricks_opp + SW_opp), g0_opp)`.
`SW` is the per-suit contiguous run of top unplayed ranks held by the
partnership; ruffs and promotion are ignored (cost below). Ties go to the
lowest card id.

## 3. Bidding Monte Carlo and nil

For each seat: draw `K_bid` independent layouts of the 39 unseen cards
(uniform 13/13/13, clockwise from the bidder), play them under level A with the
bidder leading trick 1, and record all four seats' tricks. `mu_hat` is the
bidder's mean, `p0` its zero-trick rate. The numeric bid is
`clamp(round_half_even(mu_hat), 1, 13)`.

Nil is decided once per board at b = 0 and held across arms. Both partners
compare `EV_nil` and `EV_num` on their own samples, with the partner's contract
at the partner's sample-mean tricks. If both prefer nil, the larger gap wins
(tie: lower seat index); the loser bids numeric and at least 1 (R6.4). Bias is
applied afterwards to each numeric NS seat independently (R5.1), so a nil seat
stays at 0 and the contract shifts by `2b` when both partners are numeric, `b`
when one is nil, minus any clamp loss.

## 4. Design and seeds

Boards x bias (5) x play (3) x dealer rotation (4), fully crossed; every cell is
paired within board. `master_seed = 20261129`. Board seed is
`SeedSequence(master, spawn_key=(i,))`, which equals the i-th child of
`root.spawn(N)` but does not depend on N, so a board is reproducible alone.
Each board spawns `deal, bid, bag`; bags are uniform 0-9 per partnership and
identical across cells. No global RNG state. Results are concatenated in board
index order, so worker count cannot change summation order.

Full run: n = 4,000, `K_bid = 8,192`, `B = 10,000` bootstrap resamples, 12
workers (15-minute cap). Smoke: n = 24, `K_bid = 2,048`, 1 worker, and it is
never reported as a result. The smoke config uses smaller robustness
subsamples (all 24 boards for R4/R5, 4 for R6).

## 5. Simplifications and cost if wrong

| # | Simplification | Cost if wrong |
|---|---|---|
| 1 | Bidding MC uses level-A play, not the cell's level | Bids are systematically low under B/C; paired bias contrasts are unaffected, the level of the b=0 cell is not. Bounded by the measured A-to-B difference, reported |
| 2 | Bidder always leads trick 1 in the MC | Positional bias in `mu_hat` of order the first-lead effect; the same convention is applied to all four seats, so it is not a between-seat contrast |
| 3 | Bids are simultaneous; no bidder reads another bid | Removes the informational value of bidding order; underestimates bidding skill, magnitude unmeasured (threats) |
| 4 | Nil EV uses the partner's average tricks, not the realised bid | Misclassifies nil decisions near the threshold; bounded by the measured p0 gap, reported as the nil curve |
| 5 | Level-C sure winners ignore ruffs and promotion | C is weaker than a correct evaluator; the H5 contrast is attenuated, never inflated |
| 6 | Bags are an inherited `g0` uniform 0-9, not an endogenous game state | Fixes the expected bag tax but not threshold crossings; where `g0+g_b` and `g0+g_0` straddle a multiple of 10 the paired contrast moves by 100 points. The crossing fraction is reported; R3 disagreement there is expected |
| 7 | Deals are i.i.d. across boards | No within-game bags feedback or momentum; understates full-game variance. The per-deal estimand is unaffected |
| 8 | No misdeal, reneging or penalty cards | None: such events do not arise in a deterministic engine |

Two further implementation choices, not in the spec table:

- **R4 alternative bidding model** reuses the realised b=0 partnership
  contracts. Level B needs a contract; simulating at contract 0 makes the
  policy play to lose and every bid moves, which is not the intended
  alternative. Cost if wrong: R4's disagreement rate may be pessimistic.
- **`mechanical_cost.csv` bag crossing adjustment.** The spec's §9.4 parenthetical
  adds `100*(floor((g0+g')/10) - floor((g0+g)/10))` to the pre-bag table entry.
  The scorer-consistent correction is the negative of that, because the penalty
  is subtracted: `100*(floor((g0+g)/10) - floor((g0+g')/10))`. The code and the
  forced-bid test use the scorer-consistent sign; a worked example (c=8, T=9,
  g0=9) gives -81, not -281.

## 6. Statistics

- Point estimates: means over boards of within-board quantities.
- 95% CIs: paired percentile bootstrap over boards, resampling the whole board
  vector (15 cells x 4 rotations together), `B = 10,000` for headline tables,
  capped at 2,000 for variance and mechanical-cost bands.
- Proportions: Wilson score intervals. Paired binary: exact McNemar. Multiplicity:
  Holm within each named family. Bootstrap p-values are two-sided except H1's
  one-sided members, floored at `1/B`.
- Variance: balanced four-way partition with nine terms; `deal×bias×play` is
  labelled structure, `rotation_within_cell` is the error row. `eta2` is the
  share of total variance over the `n x 15 x 4` observations, never of
  between-cell variance and never of "Spades". Shapley/LMG is a separate
  estimand (`phi_f = eta2_f + 1/2 sum eta2_fg + 1/3 eta2_fgh`), not a check.

## 7. Reproducibility

`make setup`, `make test`, `make smoke`, `make verify`. `make verify` recomputes
cell means, contrasts, variance shares and mechanical costs from
`summaries/board_cells.npz` and checks the manifest digest and figure/report
presence. The board table is a committed derived summary (not a raw log): without
it the verifier would only compare summaries with themselves. Byte-identical
reruns are checked by the CI smoke with 1 and 4 workers, comparing summary
hashes.
