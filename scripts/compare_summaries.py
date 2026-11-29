#!/usr/bin/env python
"""Compare summary hashes from two runs (worker-count reproducibility gate)."""

from __future__ import annotations

import hashlib
import os
import sys

FILES = (
    "cells.csv",
    "contrasts.csv",
    "mechanical_cost.csv",
    "margins.csv",
    "variance.csv",
    "nil_curve.csv",
    "nil_realised.csv",
    "robustness.csv",
    "board_cells.npz",
)


def sha(path: str) -> str:
    with open(path, "rb") as fh:
        return hashlib.sha256(fh.read()).hexdigest()


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 2:
        print("usage: compare_summaries.py RUN_A RUN_B")
        return 2
    failures = 0
    for name in FILES:
        a = os.path.join(argv[0], "summaries", name)
        b = os.path.join(argv[1], "summaries", name)
        same = os.path.exists(a) and os.path.exists(b) and sha(a) == sha(b)
        print(("PASS " if same else "FAIL ") + name)
        failures += int(not same)
    print(f"compare: {failures} mismatch(es)")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
