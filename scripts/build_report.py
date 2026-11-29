#!/usr/bin/env python
"""Generate the static report from committed summaries."""

from __future__ import annotations

import argparse

from spadescal.report import build


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifacts", default="artifacts")
    parser.add_argument("--out", default="reports")
    args = parser.parse_args()
    path = build(args.artifacts, args.out)
    print(path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
