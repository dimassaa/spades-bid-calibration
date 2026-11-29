"""Experiment driver: boards, bid calibration, the 15-cell grid, summaries.

Seeds follow SPEC 4.4: ``SeedSequence(master_seed)`` spawns one child per board
(the child's spawn key is the board index, so a board is independent of how
many boards run in the same command). Each board then spawns ``deal, bid, bag``
and nothing touches global RNG state.

The parent concatenates per-board blocks in board-index order, so worker count
cannot change float summation order. The grid is the crossed 5 biases x 3 play
levels x 4 dealer rotations; bias is applied to each numeric NS bid
independently (R5.1) and the nil configuration is fixed at b = 0.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from multiprocessing import Pool

import numpy as np

from .bidding import apply_bias, bids_from_records, mc_tricks_all, nil_decisions, split_half_agreement
from .cards import hand_masks
from .golden import EXPLORER_SELFCHECK
from .play import play_batch
from .play_c import play_c
from .scoring import score_deal

BIASES = (-2, -1, 0, 1, 2)
LEVELS = ("A", "B", "C")
ROTATIONS = (0, 1, 2, 3)
VARIANT_ID = "PAGAT-BASIC-4P-2026"


def base_config(smoke: bool = False, workers: int = 1, out: str = "artifacts") -> dict:
    """Return the complete run configuration (also the digest input)."""
    if smoke:
        n = 24
        k_bid = 2048
        n_r4 = n
        n_r5 = n
        n_r6 = max(4, n // 6)
        bootstrap = 2000
    else:
        n = 4000
        k_bid = 8192
        n_r4 = 500
        n_r5 = 500
        n_r6 = 40
        bootstrap = 10000
    return {
        "mode": "smoke" if smoke else "full",
        "master_seed": 20261129,
        "n_boards": n,
        "K_bid": k_bid,
        "biases": list(BIASES),
        "play_levels": list(LEVELS),
        "rotations": list(ROTATIONS),
        "variant_id": VARIANT_ID,
        "nil_policy_id": "EV_NIL_GT_EV_NUM",
        "nil_threshold": 0.0,
        "bag_model": "uniform_g0_0_9",
        "n_r4": n_r4,
        "n_r5": n_r5,
        "n_r6": n_r6,
        "r6_K": 131072,
        "bootstrap_B": bootstrap,
        "workers": int(workers),
        "out": out,
    }


def canonical_json(obj) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def digest(config: dict) -> str:
    """SHA-256 of the canonical configuration JSON."""
    return hashlib.sha256(canonical_json(config).encode()).hexdigest()


def board_seed(master_seed: int, index: int) -> np.random.SeedSequence:
    return np.random.SeedSequence(int(master_seed), spawn_key=(int(index),))


def _contract_net(contract: int, tricks: int, g0: int, nil_bags: int) -> int:
    points = 10 * contract + (tricks - contract) if tricks >= contract else -10 * contract
    total = int(g0) + max(0, tricks - contract) + int(nil_bags)
    return points - 100 * (total // 10)


def _deal(config: dict, index: int):
    ss = board_seed(config["master_seed"], index)
    deal_ss, bid_ss, bag_ss = ss.spawn(3)
    deck = np.random.default_rng(deal_ss).permutation(52)
    hands = hand_masks([deck[0:13], deck[13:26], deck[26:39], deck[39:52]])
    g0 = np.random.default_rng(bag_ss).integers(0, 10, size=2)
    return hands, g0, np.random.default_rng(bid_ss)


def compute_board(config: dict, index: int) -> dict:
    """Run one board: bid MC, nil arbitration, 15-cell grid, provenance."""
    hands, g0, rng_bid = _deal(config, index)
    k_bid = config["K_bid"]
    samples = [mc_tricks_all(hands[seat], k_bid, rng_bid, seat) for seat in range(4)]
    decisions = nil_decisions(samples)
    records = decisions["seats"]
    bids = bids_from_records(records)
    nil_seats = decisions["nil_seats"]

    biases = list(config["biases"])
    play_levels = list(config["play_levels"])
    rotations = list(config["rotations"])

    contracts = []
    for b in biases:
        shifted = apply_bias(bids, b)
        c_ns = sum(shifted["bids"][s] for s in (0, 2) if shifted["bids"][s] > 0)
        c_ew = sum(bids[s] for s in (1, 3) if bids[s] > 0)
        contracts.append((c_ns, c_ew))
    contracts = np.array(contracts, dtype=np.int64)

    nb, np_, nr = len(biases), len(play_levels), len(rotations)
    cell_tricks = np.zeros((nb, np_, nr, 4), dtype=np.int16)
    cell_scores = np.zeros((nb, np_, nr), dtype=np.int32)
    cell_bags = np.zeros((nb, np_, nr), dtype=np.int16)
    cell_made = np.zeros((nb, np_, nr), dtype=bool)

    for pi, level in enumerate(play_levels):
        if level in ("A", "B"):
            reps = nb * nr
            rep_hands = np.tile(hands[None], (reps, 1, 1))
            leaders = np.tile(np.array(rotations, dtype=np.int64), nb)
            rep_contracts = np.repeat(contracts, nr, axis=0)
            tricks = play_batch(rep_hands, leaders, level=level, contracts=rep_contracts)
            cell_tricks[:, pi] = tricks.reshape(nb, nr, 4)
        else:
            for bi in range(nb):
                for ri, rot in enumerate(rotations):
                    out = play_c(
                        hands,
                        leader=rot,
                        contracts=contracts[bi],
                        bags=g0,
                    )
                    cell_tricks[bi, pi, ri] = out

    for bi, b in enumerate(biases):
        cell_bids = apply_bias(bids, b)["bids"]
        for pi in range(np_):
            for ri in range(nr):
                tricks = [int(x) for x in cell_tricks[bi, pi, ri]]
                scored = score_deal(cell_bids, tricks, nil_seats, {"NS": int(g0[0]), "EW": int(g0[1])})
                cell_scores[bi, pi, ri] = scored["NS"]["net"]
                cell_bags[bi, pi, ri] = scored["NS"]["bags_added"]
                c = contracts[bi, 0]
                t_ns = sum(tricks[s] for s in (0, 2) if s not in nil_seats)
                cell_made[bi, pi, ri] = c > 0 and t_ns >= c

    # Arm data for the forced-bid closed-form check (level A is contract-blind).
    arms = (1, 2, 3)  # bias -1, 0, +1
    arm_contracts = contracts[arms, 0].copy()
    arm_tricks = cell_tricks[arms, 0].copy()
    arm_scores = cell_scores[arms, 0].copy()

    # Mechanical cost inputs at b = 0, level A, every rotation.
    c0 = int(contracts[2, 0])
    nil_ns = [s for s in (0, 2) if s in nil_seats]
    mech = np.zeros(4)
    margins = np.zeros(nr, dtype=np.int16)
    uncrossed = np.zeros(nr, dtype=bool)
    for ri in range(nr):
        tricks = [int(x) for x in cell_tricks[2, 0, ri]]
        t_ns = sum(tricks[s] for s in (0, 2) if s not in nil_seats)
        nil_bags_r = sum(tricks[s] for s in nil_ns)
        margins[ri] = t_ns - c0
        base = _contract_net(c0, t_ns, int(g0[0]), nil_bags_r)
        deltas = []
        crossing = False
        total0 = int(g0[0]) + max(0, t_ns - c0) + nil_bags_r
        for shift in (1, -1, 2, -2):
            c = c0 + shift
            val = _contract_net(c, t_ns, int(g0[0]), nil_bags_r)
            deltas.append(val - base)
            total = int(g0[0]) + max(0, t_ns - c) + nil_bags_r
            if total // 10 != total0 // 10:
                crossing = True
        mech += np.array(deltas, dtype=float) / nr
        uncrossed[ri] = not crossing

    raw = np.rint([records[s]["mu_hat"] for s in range(4)])
    clamp_count = int(np.sum((raw < 1) | (raw > 13)))
    split = split_half_agreement(samples)

    return {
        "hands": hands,
        "g0": g0.astype(np.int16),
        "bids": np.array(bids, dtype=np.int16),
        "nil_seats": np.array(sorted(nil_seats), dtype=np.int8),
        "contracts": contracts.astype(np.int16),
        "cell_tricks": cell_tricks,
        "cell_scores": cell_scores,
        "cell_bags": cell_bags,
        "cell_made": cell_made,
        "arm_contracts": arm_contracts.astype(np.int16),
        "arm_tricks": arm_tricks,
        "arm_scores": arm_scores,
        "mu": np.array([records[s]["mu_hat"] for s in range(4)], dtype=float),
        "p0": np.array([records[s]["p0"] for s in range(4)], dtype=float),
        "gap": np.array([records[s]["gap"] for s in range(4)], dtype=float),
        "mech": mech,
        "margins": margins,
        "uncrossed": uncrossed,
        "clamp_count": np.int8(clamp_count),
        "split_agree": np.int8(split["agree"]),
        "split_total": np.int8(split["total"]),
    }


def _worker(payload):
    config, index = payload
    return compute_board(config, index)


def run(config: dict, board_indices=None) -> dict:
    """Run the main experiment and return per-board arrays in index order."""
    n = config["n_boards"]
    indices = list(range(n)) if board_indices is None else [int(i) for i in board_indices]
    workers = max(1, int(config.get("workers", 1)))
    started = time.perf_counter()
    if workers == 1 or len(indices) == 1:
        blocks = [compute_board(config, i) for i in indices]
    else:
        chunks = max(1, len(indices) // (workers * 4))
        with Pool(workers) as pool:
            blocks = pool.map(_worker, [(config, i) for i in indices], chunksize=chunks)
    wall = time.perf_counter() - started

    array_keys = [
        k
        for k in blocks[0]
        if k != "nil_seats" and isinstance(blocks[0][k], (np.ndarray, np.generic))
    ]
    result = {k: np.stack([np.asarray(b[k]) for b in blocks]) for k in array_keys}
    result["nil_seats"] = [set(int(s) for s in b["nil_seats"]) for b in blocks]
    result["indices"] = np.array(indices, dtype=np.int64)
    result["config"] = config
    result["wall_clock_s"] = wall
    return result


def result_hash(result: dict) -> str:
    h = hashlib.sha256()
    for key in ("cell_scores", "cell_tricks", "cell_bags", "bids", "contracts"):
        h.update(np.ascontiguousarray(result[key]).tobytes())
    return h.hexdigest()


# ---------------------------------------------------------------------------
# Summaries and manifest
# ---------------------------------------------------------------------------


def _fmt(value) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, (bool, np.bool_)):
        return "1" if value else "0"
    if isinstance(value, (int, np.integer)):
        return str(int(value))
    return "%.10g" % float(value)


def _bootstrap_means(values: np.ndarray, B: int, rng: np.random.Generator) -> np.ndarray:
    n = values.shape[0]
    flat = values.reshape(n, -1)
    out = np.empty((B, flat.shape[1]), dtype=float)
    for i in range(B):
        idx = rng.integers(0, n, size=n)
        out[i] = flat[idx].mean(axis=0)
    return out


def write_cells(result: dict, summaries_dir: str) -> list[dict]:
    scores = result["cell_scores"].astype(float)
    n, nb, np_, nr = scores.shape
    board_cell = scores.mean(axis=3).reshape(n, nb * np_)
    config = result["config"]
    B = config["bootstrap_B"]
    rng = np.random.default_rng(config["master_seed"] + 101)
    boot = _bootstrap_means(board_cell, B, rng)
    lo = np.percentile(boot, 2.5, axis=0).reshape(nb, np_)
    hi = np.percentile(boot, 97.5, axis=0).reshape(nb, np_)
    mean = board_cell.mean(axis=0).reshape(nb, np_)
    sd = board_cell.std(axis=0, ddof=1).reshape(nb, np_)
    bags = result["cell_bags"].astype(float).mean(axis=(0, 3))
    made = result["cell_made"].astype(float).mean(axis=(0, 3))

    rows = []
    for bi, b in enumerate(config["biases"]):
        for pi, p in enumerate(config["play_levels"]):
            rows.append(
                {
                    "bias": b,
                    "play": p,
                    "n_boards": n,
                    "mean_points": mean[bi, pi],
                    "ci_lo": lo[bi, pi],
                    "ci_hi": hi[bi, pi],
                    "sd_points": sd[bi, pi],
                    "mean_bags": bags[bi, pi],
                    "bid_made_rate": made[bi, pi],
                }
            )
    os.makedirs(summaries_dir, exist_ok=True)
    path = os.path.join(summaries_dir, "cells.csv")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("bias,play,n_boards,mean_points,ci_lo,ci_hi,sd_points,mean_bags,bid_made_rate\n")
        for row in rows:
            fh.write(",".join(_fmt(row[k]) for k in row) + "\n")
    return rows


def prereg_commit() -> str:
    try:
        out = subprocess.run(
            ["git", "log", "-1", "--format=%H", "--", "docs/preregistration.md"],
            capture_output=True,
            text=True,
            check=True,
            cwd=os.path.dirname(os.path.dirname(os.path.dirname(__file__))),
        ).stdout.strip()
        return out or "uncommitted"
    except Exception:
        return "uncommitted"


def code_sha256() -> str:
    root = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "src", "spadescal")
    h = hashlib.sha256()
    for name in sorted(os.listdir(root)):
        if name.endswith(".py"):
            with open(os.path.join(root, name), "rb") as fh:
                h.update(fh.read())
    return h.hexdigest()


def make_manifest(result: dict, command: str, extra: dict | None = None) -> dict:
    config = result["config"]
    n = config["n_boards"]
    main_playouts = n * (4 * config["K_bid"] + 15 * 4)
    wall = float(result["wall_clock_s"])
    manifest = {
        "master_seed": config["master_seed"],
        "n_boards": n,
        "K_bid": config["K_bid"],
        "biases": list(config["biases"]),
        "play_levels": list(config["play_levels"]),
        "rotations": list(config["rotations"]),
        "variant_id": config["variant_id"],
        "nil_policy_id": config["nil_policy_id"],
        "nil_threshold": config["nil_threshold"],
        "bag_model": config["bag_model"],
        "split_half_disagreement": float(
            1.0 - np.mean(result["split_agree"] / np.maximum(1, result["split_total"]))
        ),
        "python_version": os.sys.version.split()[0],
        "numpy_version": np.__version__,
        "code_sha256": code_sha256(),
        "prereg_commit": prereg_commit(),
        "commands": [command],
        "wall_clock_s": wall,
        "measured_us_per_playout": 1e6 * wall * max(1, config.get("workers", 1)) / main_playouts,
        "mode": config["mode"],
        "bootstrap_B": config["bootstrap_B"],
        "explorer_selfcheck": EXPLORER_SELFCHECK,
    }
    if extra:
        manifest.update(extra)
    digest_input = {k: v for k, v in manifest.items() if k not in ("wall_clock_s", "commands", "digest")}
    manifest["digest"] = hashlib.sha256(canonical_json(digest_input).encode()).hexdigest()
    return manifest


def write_manifest(result: dict, out_dir: str, command: str, extra: dict | None = None) -> dict:
    manifest = make_manifest(result, command, extra=extra)
    os.makedirs(out_dir, exist_ok=True)
    with open(os.path.join(out_dir, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return manifest


def write_deals_summary(result: dict, summaries_dir: str, manifest: dict) -> dict:
    config = result["config"]
    totals = max(1, int(np.sum(result["split_total"])))
    summary = {
        "n_boards": int(config["n_boards"]),
        "master_seed": int(config["master_seed"]),
        "K_bid": int(config["K_bid"]),
        "wall_clock_s": float(result["wall_clock_s"]),
        "clamp_rate": float(np.sum(result["clamp_count"]) / (4 * config["n_boards"])),
        "split_half_disagreement": manifest["split_half_disagreement"],
        "digest": manifest["digest"],
    }
    os.makedirs(summaries_dir, exist_ok=True)
    with open(os.path.join(summaries_dir, "deals_summary.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, indent=2, sort_keys=True)
        fh.write("\n")
    return summary


def write_summaries(result: dict, out_dir: str, command: str, extra: dict | None = None) -> dict:
    summaries_dir = os.path.join(out_dir, "summaries")
    manifest = write_manifest(result, out_dir, command, extra=extra)
    write_cells(result, summaries_dir)
    write_deals_summary(result, summaries_dir, manifest)
    return manifest
