"""Analysis: closed-form bid-error costs, contrasts, variance, robustness.

Everything here reads the per-board block returned by :mod:`spadescal.experiment`;
the summary writers persist the tables in ``artifacts/summaries``. Bootstrap
intervals are percentile intervals over boards, resampling the whole board
vector so the 15 cells stay paired.
"""

from __future__ import annotations

import csv
import hashlib
import math
import os
from multiprocessing import Pool

import numpy as np

from .bidding import apply_bias, mc_tricks_all
from .cards import hand_masks
from .play import play_batch
from .play_c import play_c
from .scoring import contract_score, score_deal
from .variance import TERMS, _partition_from_cells, variance_partition
from .experiment import write_cells, write_deals_summary, write_manifest
from .golden import write_golden

MDE_80 = 3.32  # SPEC 4.2: 2.802 * 75 / sqrt(4000)
BIAS_LEVELS = ("A", "B", "C")


# ---------------------------------------------------------------------------
# Exact costs and basic statistics
# ---------------------------------------------------------------------------


def closed_form(c: int, m: int) -> dict:
    """Pre-bag marginal cost of one- and two-step bid errors (SPEC 3.6).

    ``None`` marks a shift that would leave the numeric contract range
    (``c - 1 < 1``). The returned values exclude the bag penalty; the caller
    adds ``100*(decade(base) - decade(shifted))`` when a threshold is crossed.
    """
    out = {
        "d1_plus": 9 if m >= 1 else (-(20 * c + 10) if m == 0 else -10),
        "d1_minus": -9 if m >= 0 else ((20 * c - 10) if m == -1 else 10),
        "d2_plus": 18 if m >= 2 else (-(20 * c + 21) if m == 1 else (-(20 * c + 20) if m == 0 else -20)),
        "d2_minus": -18 if m >= 0 else ((20 * c - 19) if m == -1 else ((20 * c - 20) if m == -2 else 20)),
    }
    if c - 1 < 1:
        out["d1_minus"] = None
    if c - 2 < 1:
        out["d2_minus"] = None
    return out


def _contract_net(c: int, tricks: int, g0: int, nil_bags: int) -> int:
    points = contract_score(c, tricks)
    total = int(g0) + max(0, tricks - c) + int(nil_bags)
    return points - 100 * (total // 10)


def mechanical_cost_table(tricks, contracts, g0, nil_bags=0) -> dict:
    """Population mechanical cost by b=0 contract level, from the exact scorer.

    ``tricks`` and ``contracts`` are per-board (or per-rotation) pairs; entries
    are averaged within each contract level. ``n_uncrossed`` counts the pairs
    where none of the four shifted contracts crosses a bag decade.
    """
    tricks = np.asarray(tricks, dtype=int)
    contracts = np.asarray(contracts, dtype=int)
    g0 = np.broadcast_to(np.asarray(g0, dtype=int), tricks.shape)
    nil_bags = np.broadcast_to(np.asarray(nil_bags, dtype=int), tricks.shape)
    out: dict[int, dict] = {}
    for c in sorted(set(int(x) for x in contracts)):
        mask = contracts == c
        base = np.array([_contract_net(int(c), int(t), int(g), int(nb)) for t, g, nb in zip(tricks[mask], g0[mask], nil_bags[mask])], dtype=float)
        rows = {"e_d1_plus": [], "e_d1_minus": [], "e_d2_plus": [], "e_d2_minus": []}
        uncrossed = 0
        for t, g, nb in zip(tricks[mask], g0[mask], nil_bags[mask]):
            total0 = int(g) + max(0, int(t) - int(c)) + int(nb)
            crossed = False
            for shift, key in ((1, "e_d1_plus"), (-1, "e_d1_minus"), (2, "e_d2_plus"), (-2, "e_d2_minus")):
                cc = int(c) + shift
                if cc < 1:
                    rows[key].append(np.nan)
                    continue
                total = int(g) + max(0, int(t) - cc) + int(nb)
                rows[key].append(_contract_net(cc, int(t), int(g), int(nb)) - _contract_net(int(c), int(t), int(g), int(nb)))
                if total // 10 != total0 // 10:
                    crossed = True
            uncrossed += int(not crossed)
        out[int(c)] = {
            "contract_level": int(c),
            "e_d1_plus": float(np.nanmean(rows["e_d1_plus"])) if rows["e_d1_plus"] else float("nan"),
            "e_d1_minus": float(np.nanmean(rows["e_d1_minus"])) if rows["e_d1_minus"] else float("nan"),
            "e_d2_plus": float(np.nanmean(rows["e_d2_plus"])) if rows["e_d2_plus"] else float("nan"),
            "e_d2_minus": float(np.nanmean(rows["e_d2_minus"])) if rows["e_d2_minus"] else float("nan"),
            "n_uncrossed": uncrossed,
            "n_boards": int(mask.sum()),
            "base": float(base.mean()),
        }
    return out


def wilson(k: int, n: int, z: float = 1.959963984540054) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    denom = 1.0 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return max(0.0, centre - half), min(1.0, centre + half)


def mcnemar_exact(b: int, c: int) -> float:
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(math.comb(n, i) for i in range(0, min(b, c) + 1)) / (2**n)
    return min(1.0, 2.0 * tail)


def holm(pvals) -> np.ndarray:
    p = np.asarray(pvals, dtype=float)
    k = p.size
    order = np.argsort(p)
    adjusted = np.empty(k, dtype=float)
    running = 0.0
    for rank, idx in enumerate(order):
        value = min(1.0, (k - rank) * p[idx])
        running = max(running, value)
        adjusted[idx] = running
    return adjusted


def paired_bootstrap(values, B: int, rng: np.random.Generator, statistic=np.mean) -> np.ndarray:
    values = np.asarray(values)
    n = values.shape[0]
    out = np.empty((B,) + values.shape[1:], dtype=float)
    for i in range(B):
        idx = rng.integers(0, n, size=n)
        out[i] = statistic(values[idx], axis=0)
    return out


def bootstrap_means(values, B: int, rng: np.random.Generator) -> np.ndarray:
    values = np.asarray(values, dtype=float)
    n = values.shape[0]
    flat = values.reshape(n, -1)
    out = np.empty((B, flat.shape[1]), dtype=float)
    for i in range(B):
        idx = rng.integers(0, n, size=n)
        out[i] = flat[idx].mean(axis=0)
    return out


def _contrast_table(board_cell, B: int, rng):
    """Return (est, lo, hi, p_raw, p_holm) for the 12 bias contrasts."""
    n = board_cell.shape[0]
    est = board_cell.mean(axis=0).reshape(5, 3)
    boot = bootstrap_means(board_cell, B, rng).reshape(B, 5, 3)
    ests, los, his, ps = [], [], [], []
    for bi in (0, 1, 3, 4):
        contrast = est[bi] - est[2]
        boot_c = boot[:, bi, :] - boot[:, 2, :]
        lo, hi = np.percentile(boot_c, [2.5, 97.5], axis=0)
        p = 2.0 * np.minimum((boot_c <= 0).mean(axis=0), (boot_c >= 0).mean(axis=0))
        p = np.clip(p, 1.0 / B, 1.0)
        ests.extend(contrast)
        los.extend(lo)
        his.extend(hi)
        ps.extend(p)
    ests = np.array(ests)
    p_raw = np.array(ps)
    return ests, np.array(los), np.array(his), p_raw, holm(p_raw), est


# ---------------------------------------------------------------------------
# Summary writers
# ---------------------------------------------------------------------------


def _fmt(value) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    return "%.10g" % float(value)


def write_board_table(result: dict, summaries_dir: str) -> str:
    """Persist the compact board x cell score table used by the verifier."""
    os.makedirs(summaries_dir, exist_ok=True)
    path = os.path.join(summaries_dir, "board_cells.npz")
    np.savez(
        path,
        cells=result["cell_scores"].astype(np.float32),
        contracts=result["contracts"][:, 2, 0].astype(np.int16),
        mech=result["mech"].astype(np.float32),
        g0=result["g0"].astype(np.int16),
        bids=result["bids"].astype(np.int16),
    )
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def write_contrasts(result: dict, summaries_dir: str) -> list[dict]:
    config = result["config"]
    board_cell = result["cell_scores"].astype(float).mean(axis=3)
    B = config["bootstrap_B"]
    rng = np.random.default_rng(config["master_seed"] + 202)
    ests, los, his, p_raw, p_holm, _ = _contrast_table(board_cell, B, rng)
    rows = []
    k = 0
    for bi, b in enumerate(config["biases"]):
        if b == 0:
            continue
        for pi, p in enumerate(config["play_levels"]):
            rows.append(
                {
                    "bias": b,
                    "play": p,
                    "est_points": ests[k],
                    "ci_lo": los[k],
                    "ci_hi": his[k],
                    "p_raw": p_raw[k],
                    "p_holm": p_holm[k],
                    "family": "bias_vs_reference",
                }
            )
            k += 1
    path = os.path.join(summaries_dir, "contrasts.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    return rows


def write_mechanical(result: dict, summaries_dir: str) -> list[dict]:
    config = result["config"]
    contracts = result["contracts"][:, 2, 0]
    mech = result["mech"]
    uncrossed_all = result["uncrossed"].all(axis=1)
    B = min(2000, config["bootstrap_B"])
    rng = np.random.default_rng(config["master_seed"] + 303)
    rows = []
    for c in range(1, 14):
        mask = contracts == c
        if mask.sum() == 0:
            rows.append(
                {
                    "contract_level": c,
                    "e_d1_plus": float("nan"),
                    "e_d1_minus": float("nan"),
                    "e_d2_plus": float("nan"),
                    "e_d2_minus": float("nan"),
                    "n_uncrossed": 0,
                    "ci_lo": float("nan"),
                    "ci_hi": float("nan"),
                }
            )
            continue
        values = mech[mask]
        lo, hi = np.percentile(paired_bootstrap(values[:, 2], B, rng), [2.5, 97.5])
        rows.append(
            {
                "contract_level": c,
                "e_d1_plus": float(values[:, 0].mean()),
                "e_d1_minus": float(values[:, 1].mean()),
                "e_d2_plus": float(values[:, 2].mean()),
                "e_d2_minus": float(values[:, 3].mean()),
                "n_uncrossed": int(uncrossed_all[mask].sum()),
                "ci_lo": float(lo),
                "ci_hi": float(hi),
            }
        )
    path = os.path.join(summaries_dir, "mechanical_cost.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    return rows


def write_margins(result: dict, summaries_dir: str) -> list[dict]:
    margins = result["margins"].reshape(-1)
    total = margins.size
    rows = []
    for m in range(-13, 14):
        count = int(np.sum(margins == m))
        rows.append({"margin": m, "count": count, "share": count / total if total else 0.0})
    path = os.path.join(summaries_dir, "margins.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["margin", "count", "share"])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    return rows


def bootstrap_variance_shares(Y: np.ndarray, B: int, rng: np.random.Generator) -> np.ndarray:
    """Percentile-bootstrap eta^2 shares using the balanced sufficient stats."""
    Y = np.asarray(Y, dtype=float)
    I, _, _, D = Y.shape
    X = Y.mean(axis=3)
    rot_sums = Y.sum(axis=(1, 2))
    ysum = Y.sum(axis=(1, 2, 3))
    ysq = (Y**2).sum(axis=(1, 2, 3))
    out = np.empty((B, len(TERMS)), dtype=float)
    for b in range(B):
        idx = rng.integers(0, I, size=I)
        total = float(ysum[idx].sum())
        G = total / (I * X.shape[1] * X.shape[2] * D)
        raw = _partition_from_cells(
            X[idx], D, float(ysq[idx].sum()), rot_sums[idx].sum(axis=0), I, G
        )
        ss_t = float(ysq[idx].sum()) - I * X.shape[1] * X.shape[2] * D * G * G
        for j, term in enumerate(TERMS):
            out[b, j] = raw[term][0] / ss_t
    return out


def write_variance(result: dict, summaries_dir: str) -> list[dict]:
    config = result["config"]
    Y = result["cell_scores"].astype(float)
    part = variance_partition(Y)
    B = min(2000, config["bootstrap_B"])
    rng = np.random.default_rng(config["master_seed"] + 404)
    boot = bootstrap_variance_shares(Y, B, rng)
    rows = []
    for j, term in enumerate(TERMS):
        lo, hi = np.percentile(boot[:, j], [2.5, 97.5])
        rows.append(
            {
                "term": term,
                "ss": part[term]["ss"],
                "eta2": part[term]["eta2"],
                "ci_lo": float(lo),
                "ci_hi": float(hi),
            }
        )
    path = os.path.join(summaries_dir, "variance.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["term", "ss", "eta2", "ci_lo", "ci_hi"])
        writer.writeheader()
        for row in rows:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    return rows


def write_nil(result: dict, summaries_dir: str) -> tuple[list[dict], list[dict]]:
    config = result["config"]
    mu = result["mu"].reshape(-1)
    gap = result["gap"].reshape(-1)
    nil_flags = np.zeros(mu.size, dtype=bool)
    for i, seats in enumerate(result["nil_seats"]):
        for s in seats:
            nil_flags[i * 4 + s] = True
    idx = np.clip(np.rint(mu / 0.05).astype(int), 0, 120)
    curve = []
    for b in range(121):
        mask = idx == b
        n = int(mask.sum())
        if n:
            rate = float(nil_flags[mask].mean())
            lo, hi = wilson(int(nil_flags[mask].sum()), n)
            mean_gap = float(gap[mask].mean())
            se = float(gap[mask].std(ddof=1) / math.sqrt(n)) if n > 1 else 0.0
            gap_lo, gap_hi = mean_gap - 1.96 * se, mean_gap + 1.96 * se
        else:
            rate, lo, hi = float("nan"), float("nan"), float("nan")
            mean_gap = gap_lo = gap_hi = float("nan")
        curve.append(
            {
                "mu_bin": 0.05 * b,
                "count": n,
                "mean_gap": mean_gap,
                "gap_lo": gap_lo,
                "gap_hi": gap_hi,
                "nil_rate": rate,
                "wilson_lo": lo,
                "wilson_hi": hi,
            }
        )
    path = os.path.join(summaries_dir, "nil_curve.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(curve[0]))
        writer.writeheader()
        for row in curve:
            writer.writerow({key: _fmt(value) for key, value in row.items()})

    realised = []
    for pi, level in enumerate(config["play_levels"]):
        count = 0
        success = 0
        for i, seats in enumerate(result["nil_seats"]):
            for s in seats:
                count += 1
                if int(result["cell_tricks"][i, 2, pi, 0, s]) == 0:
                    success += 1
        lo, hi = wilson(success, count)
        realised.append(
            {
                "play": level,
                "nil_count": count,
                "success_count": success,
                "wilson_lo": lo,
                "wilson_hi": hi,
            }
        )
    path = os.path.join(summaries_dir, "nil_realised.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(realised[0]))
        writer.writeheader()
        for row in realised:
            writer.writerow({key: _fmt(value) for key, value in row.items()})
    return curve, realised


# ---------------------------------------------------------------------------
# Robustness
# ---------------------------------------------------------------------------


def _sub_seed(config, index, tag):
    return np.random.default_rng(np.random.SeedSequence([int(config["master_seed"]), int(index), int(tag)]))


def _arm_contrasts(hands, bids, nil_seats, g0, config) -> np.ndarray:
    """Return the 12 bias contrasts for one board under a given bid vector."""
    biases = list(config["biases"])
    contracts = []
    for b in biases:
        shifted = apply_bias(bids, b)["bids"]
        c_ns = sum(shifted[s] for s in (0, 2) if shifted[s] > 0)
        c_ew = sum(shifted[s] for s in (1, 3) if shifted[s] > 0)
        contracts.append((c_ns, c_ew))
    scores = np.zeros((5, 3))
    for pi, level in enumerate(config["play_levels"]):
        if level in ("A", "B"):
            tricks = play_batch(
                np.tile(hands[None], (20, 1, 1)),
                np.tile(np.arange(4), 5),
                level=level,
                contracts=np.repeat(np.array(contracts), 4, axis=0),
            ).reshape(5, 4, 4)
        else:
            tricks = np.zeros((5, 4, 4), dtype=int)
            for bi in range(5):
                for rot in range(4):
                    tricks[bi, rot] = play_c(
                        hands, leader=rot, contracts=contracts[bi], bags=g0
                    )
        for bi, b in enumerate(biases):
            shifted = apply_bias(bids, b)["bids"]
            for rot in range(4):
                scores[bi, pi] += score_deal(
                    shifted,
                    [int(x) for x in tricks[bi, rot]],
                    nil_seats,
                    {"NS": int(g0[0]), "EW": int(g0[1])},
                )["NS"]["net"] / 4
    out = np.zeros(12)
    k = 0
    for bi in (0, 1, 3, 4):
        for pi in range(3):
            out[k] = scores[bi, pi] - scores[2, pi]
            k += 1
    return out


def _r4_worker(payload):
    config, index, hands, bids, nil_seats, g0 = payload
    rng = _sub_seed(config, index, 4004)
    c_ns = sum(int(bids[s]) for s in (0, 2) if bids[s] > 0)
    c_ew = sum(int(bids[s]) for s in (1, 3) if bids[s] > 0)
    # Level B needs a contract. Reuse the realised b=0 partnership contracts:
    # simulating under contract 0 would make B play to lose every trick, which
    # is not the alternative bidding model the check intends to price.
    contracts = np.tile([c_ns, c_ew], (config["K_bid"], 1))
    alt_bids = []
    changed = False
    for seat in range(4):
        if bids[seat] <= 0:
            alt_bids.append(0)
            continue
        mu = mc_tricks_all(
            hands[seat], config["K_bid"], rng, seat, level="B", contracts=contracts
        )[:, seat].mean()
        alt = int(np.clip(np.rint(mu), 1, 13))
        alt_bids.append(alt)
        changed = changed or alt != int(bids[seat])
    contrasts = _arm_contrasts(hands, alt_bids, nil_seats, g0, config)
    return changed, contrasts


def _r6_worker(payload):
    config, index, hands, bids = payload
    rng = _sub_seed(config, index, 6006)
    mismatches = 0
    total = 0
    for seat in range(4):
        if bids[seat] <= 0:
            continue
        mu = mc_tricks_all(hands[seat], config["r6_K"], rng, seat, level="A")[:, seat].mean()
        total += 1
        mismatches += int(int(np.clip(np.rint(mu), 1, 13)) != int(bids[seat]))
    return mismatches, total


def _r5_worker(payload):
    config, index, hands, bids, mu, g0 = payload
    never = [int(np.clip(np.rint(mu[s]), 1, 13)) for s in range(4)]
    biases = (-1, 0, 1)
    scores = np.zeros((3, 3))
    for pi, level in enumerate(config["play_levels"]):
        if level in ("A", "B"):
            reps = 3 * 4
            rep_hands = np.tile(hands[None], (reps, 1, 1))
            leaders = np.tile(np.arange(4), 3)
            contracts = []
            tricks_rows = []
            for b in biases:
                shifted = apply_bias(never, b)["bids"]
                c_ns = sum(shifted[s] for s in (0, 2) if shifted[s] > 0)
                c_ew = sum(shifted[s] for s in (1, 3) if shifted[s] > 0)
                contracts.append((c_ns, c_ew))
            tricks = play_batch(
                rep_hands,
                leaders,
                level=level,
                contracts=np.repeat(np.array(contracts), 4, axis=0),
            ).reshape(3, 4, 4)
        else:
            tricks = np.zeros((3, 4, 4), dtype=int)
            for bi, b in enumerate(biases):
                shifted = apply_bias(never, b)["bids"]
                c_ns = sum(shifted[s] for s in (0, 2) if shifted[s] > 0)
                c_ew = sum(shifted[s] for s in (1, 3) if shifted[s] > 0)
                for rot in range(4):
                    tricks[bi, rot] = play_c(
                        hands, leader=rot, contracts=(c_ns, c_ew), bags=g0
                    )
        for bi, b in enumerate(biases):
            shifted = apply_bias(never, b)["bids"]
            for rot in range(4):
                scores[bi, pi] += score_deal(
                    shifted,
                    [int(x) for x in tricks[bi, rot]],
                    (),
                    {"NS": int(g0[0]), "EW": int(g0[1])},
                )["NS"]["net"] / 4
    out = np.zeros(6)
    k = 0
    for bi in (0, 2):
        for pi in range(3):
            out[k] = scores[bi, pi] - scores[1, pi]
            k += 1
    return out


def _map(payloads, workers, fn):
    if not payloads:
        return []
    workers = max(1, min(int(workers), len(payloads)))
    if workers == 1:
        return [fn(p) for p in payloads]
    with Pool(workers) as pool:
        return pool.map(fn, payloads, chunksize=max(1, len(payloads) // (workers * 4)))


def run_subsamples(result: dict, workers: int = 1) -> dict:
    """Run R4/R5/R6 on the preregistered subsamples."""
    config = result["config"]
    n = result["cell_scores"].shape[0]
    hands = result["hands"]
    bids = result["bids"]
    mu = result["mu"]
    g0 = result["g0"]

    n4 = min(int(config["n_r4"]), n)
    n5 = min(int(config["n_r5"]), n)
    n6 = min(int(config["n_r6"]), n)
    r4 = _map(
        [(config, i, hands[i], bids[i], result["nil_seats"][i], g0[i]) for i in range(n4)],
        workers,
        _r4_worker,
    )
    r5 = _map(
        [(config, i, hands[i], bids[i], mu[i], g0[i]) for i in range(n5)],
        workers,
        _r5_worker,
    )
    r6 = _map([(config, i, hands[i], bids[i]) for i in range(n6)], workers, _r6_worker)
    return {"r4": r4, "r5": r5, "r6": r6}


def write_robustness(result: dict, summaries_dir: str, subsamples: dict) -> list[dict]:
    config = result["config"]
    board_cell = result["cell_scores"].astype(float).mean(axis=3)
    B = min(2000, config["bootstrap_B"])
    rng = np.random.default_rng(config["master_seed"] + 505)
    ests, los, his, _, _, est_grid = _contrast_table(board_cell, B, rng)
    indices = result["indices"]
    rows = []

    # R1: even vs odd board index, each half inside the full 95% CI.
    halves = []
    for parity in (0, 1):
        mask = indices % 2 == parity
        if mask.sum() < 2:
            halves.append(None)
            continue
        half = board_cell[mask].mean(axis=0)
        half_est = np.array([half[b] - half[2] for b in (0, 1, 3, 4)]).reshape(12)
        halves.append(half_est)
    if all(h is not None for h in halves):
        inside = sum(
            1
            for j in range(12)
            if los[j] <= halves[0][j] <= his[j] and los[j] <= halves[1][j] <= his[j]
        )
        rows.append({"check": "R1_seed_split", "estimate": inside / 12, "agree": inside == 12, "note": f"{inside}/12 contrasts inside full CI"})
    else:
        rows.append({"check": "R1_seed_split", "estimate": float("nan"), "agree": False, "note": "too few boards per half"})

    # R2: median per-deal score instead of the mean.
    med = np.median(board_cell, axis=0).reshape(5, 3)
    med_est = np.array([med[b] - med[2] for b in (0, 1, 3, 4)]).reshape(12)
    same = sum(1 for j in range(12) if np.sign(med_est[j]) == np.sign(ests[j]) and ests[j] != 0)
    rows.append({"check": "R2_median_metric", "estimate": same / 12, "agree": same == 12, "note": f"{same}/12 signs unchanged"})

    # R3: g0 = 0, evaluated on boards with no bag-threshold crossing.
    biases = list(config["biases"])
    differences = []
    crossing = []
    for i in range(result["cell_scores"].shape[0]):
        crossing_flag = False
        diff = np.zeros((5, 3))
        for bi, b in enumerate(biases):
            shifted = apply_bias([int(x) for x in result["bids"][i]], b)["bids"]
            nil = result["nil_seats"][i]
            for pi in range(3):
                s0 = 0.0
                s1 = 0.0
                for ri in range(4):
                    tricks = [int(x) for x in result["cell_tricks"][i, bi, pi, ri]]
                    s1 += score_deal(shifted, tricks, nil, {"NS": 0, "EW": 0})["NS"]["net"] / 4
                    s0 += result["cell_scores"][i, bi, pi, ri] / 4
                    total = int(result["g0"][i, 0]) + int(result["cell_bags"][i, bi, pi, ri])
                    if total // 10 != int(result["cell_bags"][i, bi, pi, ri]) // 10:
                        crossing_flag = True
                diff[bi, pi] = s0 - s1
        differences.append(diff)
        crossing.append(crossing_flag)
    differences = np.array(differences)
    crossing = np.array(crossing)
    subset = ~crossing if (~crossing).sum() >= 2 else np.ones_like(crossing)
    shift = 0.0
    for b in (0, 1, 3, 4):
        shift = max(shift, abs(float(np.mean(differences[subset, b, :] - differences[subset, 2, :]))))
    rows.append(
        {
            "check": "R3_zero_bags",
            "estimate": shift,
            "agree": shift < MDE_80,
            "note": f"max shift {shift:.3f} on {int(subset.sum())}/{len(crossing)} non-crossing boards",
        }
    )

    # R4: level-B bidding model on the subsample.
    r4 = subsamples["r4"]
    if r4:
        changed = np.array([x[0] for x in r4])
        rate = float(changed.mean())
        n4 = changed.size
        main = np.zeros(12)
        k = 0
        for bi in (0, 1, 3, 4):
            for pi in range(3):
                main[k] = float(np.mean(board_cell[:n4, bi, pi] - board_cell[:n4, 2, pi]))
                k += 1
        alt = np.array([x[1] for x in r4]).mean(axis=0)
        diff = float(np.abs(alt - main).max())
        agree = rate < 0.10 or diff < MDE_80
        rows.append({"check": "R4_level_b_bids", "estimate": rate, "agree": agree, "note": f"{n4} boards, contract-change rate {rate:.3f}, max headline shift {diff:.3f}"})
    else:
        rows.append({"check": "R4_level_b_bids", "estimate": float("nan"), "agree": False, "note": "subsample disabled"})

    # R5: never-nil arm on the subsample.
    r5 = subsamples["r5"]
    if r5:
        never = np.array(r5)  # (boards, 6): b=-1,+1 x A,B,C
        n5 = never.shape[0]
        main = np.zeros(6)
        k = 0
        for bi in (1, 3):
            for pi in range(3):
                main[k] = float(np.mean(board_cell[:n5, bi, pi] - board_cell[:n5, 2, pi]))
                k += 1
        diff = np.abs(never.mean(axis=0) - main)
        worst = float(diff.max())
        rows.append({"check": "R5_never_nil", "estimate": worst, "agree": worst < MDE_80, "note": f"max contrast difference {worst:.3f} over {n5} boards"})
    else:
        rows.append({"check": "R5_never_nil", "estimate": float("nan"), "agree": False, "note": "subsample disabled"})

    # R6: bidding-noise audit at K = 131072.
    r6 = subsamples["r6"]
    if r6:
        mismatches = sum(x[0] for x in r6)
        total = sum(x[1] for x in r6)
        rate = mismatches / total if total else 0.0
        rows.append({"check": "R6_bid_noise", "estimate": rate, "agree": rate <= 0.03, "note": f"{mismatches}/{total} player-bids changed at K=131072"})
    else:
        rows.append({"check": "R6_bid_noise", "estimate": float("nan"), "agree": False, "note": "subsample disabled"})

    path = os.path.join(summaries_dir, "robustness.csv")
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["check", "estimate", "agree", "note"])
        writer.writeheader()
        for row in rows:
            writer.writerow(
                {
                    "check": row["check"],
                    "estimate": _fmt(row["estimate"]),
                    "agree": "true" if row["agree"] else "false",
                    "note": row["note"],
                }
            )
    return rows


def analyze(result: dict, summaries_dir: str, workers: int = 1) -> dict:
    os.makedirs(summaries_dir, exist_ok=True)
    subsamples = run_subsamples(result, workers)
    write_contrasts(result, summaries_dir)
    write_mechanical(result, summaries_dir)
    write_margins(result, summaries_dir)
    write_variance(result, summaries_dir)
    write_nil(result, summaries_dir)
    write_robustness(result, summaries_dir, subsamples)
    return subsamples


def build_artifacts(result: dict, out_dir: str, command: str, workers: int = 1) -> dict:
    """Write the complete summary chain and return the manifest."""
    summaries_dir = os.path.join(out_dir, "summaries")
    os.makedirs(summaries_dir, exist_ok=True)
    write_cells(result, summaries_dir)
    sha = write_board_table(result, summaries_dir)
    analyze(result, summaries_dir, workers=workers)
    write_golden(summaries_dir)
    manifest = write_manifest(result, out_dir, command, extra={"board_cells_sha256": sha})
    write_deals_summary(result, summaries_dir, manifest)
    return manifest
