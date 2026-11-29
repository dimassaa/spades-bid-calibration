"""Balanced four-way variance partition and the Shapley/LMG decomposition.

The design is boards x bias x play x dealer rotation, balanced and fully
crossed. The reported partition follows SPEC 5.5: seven treatment terms (deal,
bias, play and their interactions), the rotation main effect, and
``rotation_within_cell`` which absorbs every rotation x treatment interaction
plus pure within-cell replication.

``eta2`` is the share of total variance over the I x B x P x D observations,
never of between-cell variance. With orthogonal factors these sums of squares
are unique, so the implementation check is order invariance, not a second
model.
"""

from __future__ import annotations

from collections import OrderedDict

import numpy as np

TERMS = (
    "deal",
    "bias",
    "play",
    "deal×bias",
    "deal×play",
    "bias×play",
    "bias×play×deal",
    "rotation",
    "rotation_within_cell",
)

_FACTORS = ("deal", "bias", "play", "rotation")


def _partition_from_cells(X: np.ndarray, D: int, total_ss: float, rot_sums, I: int, G: float):
    """Treatment SS from cell means ``X`` (I, B, P), scaled by D rotations."""
    B, P = X.shape[1], X.shape[2]
    m_i = X.mean(axis=(1, 2))
    m_b = X.mean(axis=(0, 2))
    m_p = X.mean(axis=(0, 1))
    m_ib = X.mean(axis=2)
    m_ip = X.mean(axis=1)
    m_bp = X.mean(axis=0)

    ss_a = D * B * P * np.sum((m_i - G) ** 2)
    ss_b = D * I * P * np.sum((m_b - G) ** 2)
    ss_p = D * I * B * np.sum((m_p - G) ** 2)
    ss_ab = D * P * np.sum((m_ib - m_i[:, None] - m_b[None, :] + G) ** 2)
    ss_ac = D * B * np.sum((m_ip - m_i[:, None] - m_p[None, :] + G) ** 2)
    ss_bc = D * I * np.sum((m_bp - m_b[:, None] - m_p[None, :] + G) ** 2)
    resid3 = (
        X
        - m_ib[:, :, None]
        - m_ip[:, None, :]
        - m_bp[None, :, :]
        + m_i[:, None, None]
        + m_b[None, :, None]
        + m_p[None, None, :]
        - G
    )
    ss_abc = D * float(np.sum(resid3**2))

    m_d = np.asarray(rot_sums, dtype=float) / max(1, I * B * P)
    ss_d = I * B * P * float(np.sum((m_d - G) ** 2))

    ss_t = float(total_ss) - I * B * P * D * G * G
    treatment = ss_a + ss_b + ss_p + ss_ab + ss_ac + ss_bc + ss_abc
    ss_within = ss_t - treatment - ss_d
    if ss_within < -1e-6 * max(ss_t, 1.0):
        raise ValueError("variance partition produced a negative error term")
    return {
        "deal": (ss_a, I - 1),
        "bias": (ss_b, B - 1),
        "play": (ss_p, P - 1),
        "deal×bias": (ss_ab, (I - 1) * (B - 1)),
        "deal×play": (ss_ac, (I - 1) * (P - 1)),
        "bias×play": (ss_bc, (B - 1) * (P - 1)),
        "bias×play×deal": (ss_abc, (I - 1) * (B - 1) * (P - 1)),
        "rotation": (ss_d, D - 1),
        "rotation_within_cell": (max(0.0, ss_within), I * B * P * D - 1 - (I - 1) - (B - 1) - (P - 1) - (I - 1) * (B - 1) - (I - 1) * (P - 1) - (B - 1) * (P - 1) - (I - 1) * (B - 1) * (P - 1) - (D - 1)),
    }


def variance_partition(Y: np.ndarray) -> "OrderedDict[str, dict]":
    """Return ``term -> {ss, df, eta2}`` for Y shaped (I, B, P, D)."""
    Y = np.asarray(Y, dtype=float)
    if Y.ndim != 4:
        raise ValueError("Y must be (boards, bias, play, rotation)")
    I, B, P, D = Y.shape
    X = Y.mean(axis=3)
    total = float(Y.sum())
    total_ss = float(np.sum(Y**2))
    N = Y.size
    G = total / N
    raw = _partition_from_cells(X, D, total_ss, Y.sum(axis=(0, 1, 2)), I, G)
    ss_t = float(total_ss) - N * G * G
    out: "OrderedDict[str, dict]" = OrderedDict()
    for term in TERMS:
        ss, df = raw[term]
        out[term] = {"ss": float(ss), "df": int(df), "eta2": float(ss / ss_t)}
    return out


def variance_partition_ordered(Y: np.ndarray, axes) -> "OrderedDict[str, dict]":
    """Reorder Y's axes (named) and return the canonical partition keyed by term."""
    perm = [list(axes).index(name) for name in _FACTORS]
    return variance_partition(np.transpose(Y, perm))


def eta2(partition) -> dict:
    return {term: partition[term]["eta2"] for term in TERMS}


def bid_share_two_paths(Y: np.ndarray) -> dict:
    """Compute SS_B and SS_T by the 4-way partition and by collapsed means."""
    Y = np.asarray(Y, dtype=float)
    I, B, P, D = Y.shape
    part = variance_partition(Y)
    ss_b = part["bias"]["ss"]
    ss_t = float(np.sum((Y - Y.mean()) ** 2))

    Z = Y.mean(axis=(2, 3))  # board x bias means
    grand = Y.mean()
    ss_b2 = P * D * I * float(np.sum((Z.mean(axis=0) - grand) ** 2))
    total = 0.0
    for i in range(I):
        total += float(np.sum((Y[i] - grand) ** 2))
    return {"ss_bias": ss_b, "ss_bias_collapsed": ss_b2, "ss_total": ss_t, "ss_total_twopass": total}


def shapley_from_eta(values: dict) -> dict:
    """Shapley/LMG share for three factors from the orthogonal eta^2 table."""
    pairs = {
        ("deal", "bias"): "deal×bias",
        ("deal", "play"): "deal×play",
        ("bias", "play"): "bias×play",
    }
    phi = {}
    for factor in ("deal", "bias", "play"):
        total = values[factor]
        for other in ("deal", "bias", "play"):
            if other == factor:
                continue
            key = pairs[tuple(sorted((factor, other), key=("deal", "bias", "play").index))]
            total += 0.5 * values.get(key, 0.0)
        total += (1.0 / 3.0) * values.get("bias×play×deal", values.get("deal×bias×play", 0.0))
        phi[factor] = total
    return phi
