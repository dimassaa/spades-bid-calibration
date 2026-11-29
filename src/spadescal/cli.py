"""Command line entry point: ``python -m spadescal.cli run [--smoke|--full]``."""

from __future__ import annotations

import argparse
import os
import sys

from .analysis import build_artifacts
from .experiment import base_config, digest, run
from .figures import make_all
from .report import build


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="spadescal")
    sub = parser.add_subparsers(dest="command", required=True)
    run_cmd = sub.add_parser("run", help="run the experiment grid")
    mode = run_cmd.add_mutually_exclusive_group(required=True)
    mode.add_argument("--smoke", action="store_true", help="24 boards, K_bid=2048")
    mode.add_argument("--full", action="store_true", help="4000 boards, K_bid=8192")
    run_cmd.add_argument("--workers", type=int, default=1)
    run_cmd.add_argument("--out", default="artifacts")
    return parser


def main(argv=None) -> int:
    args = _parser().parse_args(argv)
    if args.command != "run":
        return 2
    config = base_config(smoke=args.smoke, workers=args.workers, out=args.out)
    config_digest = digest({k: v for k, v in config.items() if k not in ("workers", "out")})
    print(f"digest={config_digest}", flush=True)
    result = run(config)
    command = "python -m spadescal.cli " + " ".join(sys.argv[1:] if argv is None else argv)
    build_artifacts(result, args.out, command, workers=args.workers)
    make_all(os.path.join(args.out, "summaries"), os.path.join(args.out, "figures"))
    build(args.out, os.path.join(args.out, "reports"))
    print(f"digest={config_digest}", flush=True)
    print(f"wall_clock_s={result['wall_clock_s']:.3f}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
