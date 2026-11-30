# References

Status: all 13 entries were fetched and re-checked on **2026-11-30** (the
2026-11-29 check recorded in the spec is superseded by this one). Verification
method: Crossref metadata for each DOI (title, year, container) plus the HTTP
landing page for the two non-DOI sources. Ten of the eleven DOIs resolve at
Crossref; Holm (1979) is not deposited in Crossref and was confirmed through
OpenAlex `W2121044470` and the published article record. A source that could not
be fetched is absent rather than cited from memory; no entry below is cited from
recall.

1. McLeod, J. *Spades.* Pagat.com, page updated 2026-11-27.
   https://www.pagat.com/boston/spades.html — fetched 2026-11-30 (HTTP 200). Used
   for the frozen rule set and the worked scoring example.
2. Cohensius, G., Meir, R., Oved, N., Stern, R. (2020). Bidding in Spades.
   ECAI 2020, Frontiers in Artificial Intelligence and Applications.
   doi:10.3233/FAIA200117 — DOI resolves (Crossref, 2026-11-30). Prior Spades
   bidding agent; nil base rates.
3. Ginsberg, M. L. (2001). GIB: Imperfect information in a computationally
   challenging game. *Journal of Artificial Intelligence Research* 14:303-358.
   doi:10.1613/jair.820 — DOI resolves (Crossref, 2026-11-30). Monte Carlo
   bidding in bridge.
4. Whitehouse, D., Cowling, P. I., Powley, E. J., Rollason, J. (2013).
   Integrating Monte Carlo Tree Search with Knowledge-Based Methods to Create
   Engaging Play in a Commercial Mobile Game. *Proceedings of the AAAI
   Conference on Artificial Intelligence and Interactive Digital Entertainment*
   9:100-105. doi:10.1609/aiide.v9i1.12679 — DOI resolves (Crossref,
   2026-11-30). Commercial Spades engine; bid search rejected.
5. Keren, G. (1987). Facing uncertainty in the game of bridge: a calibration
   study. *Organizational Behavior and Human Decision Processes* 39:98-114.
   doi:10.1016/0749-5978(87)90047-1 — DOI resolves (Crossref, 2026-11-30).
   Calibration prior.
6. Arrow, K. J., Harris, T., Marschak, J. (1951). Optimal inventory policy.
   *Econometrica* 19:250-272. doi:10.2307/1906813 — DOI resolves (Crossref,
   2026-11-30). Newsvendor framing of the bid under asymmetric loss.
7. Shapley, L. S. (1953). A value for n-person games. In *Contributions to the
   Theory of Games II*, 307-317. doi:10.1515/9781400881970-018 — DOI resolves
   (Crossref, 2026-11-30). Shapley value definition.
8. Grömping, U. (2006). Relative importance for linear regression in R: the
   package relaimpo. *Journal of Statistical Software* 17(1).
   doi:10.18637/jss.v017.i01 — DOI resolves (Crossref, 2026-11-30). LMG/Shapley
   implementation.
9. Wilson, E. B. (1927). Probable inference, the law of succession, and
   statistical inference. *Journal of the American Statistical Association*
   22:209-212. doi:10.1080/01621459.1927.10502953 — DOI resolves (Crossref,
   2026-11-30). Proportion intervals.
10. McNemar, Q. (1947). Note on the sampling error of the difference between
    correlated proportions. *Psychometrika* 12:153-157.
    doi:10.1007/BF02295996 — DOI resolves (Crossref, 2026-11-30). Paired binary
    tests.
11. Efron, B. (1979). Bootstrap methods: another look at the jackknife.
    *Annals of Statistics* 7:1-26. doi:10.1214/aos/1176344552 — DOI resolves
    (Crossref, 2026-11-30). Bootstrap.
12. Holm, S. (1979). A simple sequentially rejective multiple test procedure.
    *Scandinavian Journal of Statistics* 6:65-70. JSTOR 10.2307/4615733, OpenAlex
    W2121044470 — **not deposited in Crossref** (404 on 2026-11-30); verified
    via OpenAlex metadata (Sture Holm, 1979, matching title) and the article
    record. Multiplicity.
13. Vahalia, U., Patel, J. (2025). How you win at bridge. Bridge Winners,
    2025-10-15. https://bridgewinners.com/article/view/how-you-win-at-bridge/ —
    fetched 2026-11-30 (HTTP 200; page dated 2025-10-15). **Non-peer-reviewed,
    preliminary.** Cited only as an observational bridge comparison of bid
    versus play; not used for any Spades estimate and not compared with points
    per deal.

## Dropped sources

Kruger & Dunning (1999), Moore & Healy (2008) and Thaler (1988) were removed in
the spec's Phase A review because the article never cites them. They are not
listed above: a reference that is not used is padding.
