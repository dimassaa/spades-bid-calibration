#!/usr/bin/env python
"""Reproduce entry point used by the Makefile (thin wrapper around the CLI)."""

from __future__ import annotations

import argparse

from spadescal.cli import main


def build_argv() -> list[str]:
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("smoke", "full"), default="full")
    parser.add_argument("--workers", type=int, default=12)
    parser.add_argument("--out", default="artifacts")
    args = parser.parse_args()
    flag = "--smoke" if args.mode == "smoke" else "--full"
    return ["run", flag, "--workers", str(args.workers), "--out", args.out]


if __name__ == "__main__":
    raise SystemExit(main(build_argv()))
