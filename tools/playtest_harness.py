#!/usr/bin/env python3
"""Headless playtest harness — repeatable bot runs and a baseline report.

Usage:
  python tools/playtest_harness.py
  python tools/playtest_harness.py --seeds 1,7,42 --strategies idle,greedy,merge
  python tools/playtest_harness.py --directive PowerSort --waves 12 --json
  python tools/playtest_harness.py --all-directives --seeds 1 --strategies greedy
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.playtest import (
    DEFAULT_DIRECTIVE,
    DEFAULT_SEEDS,
    DEFAULT_STRATEGIES,
    format_summary,
    known_directives,
    parse_csv_ints,
    parse_csv_names,
    run_suite,
    summarize,
)


def main(argv=None):
    p = argparse.ArgumentParser(description="Run headless Tower Defense playtests")
    p.add_argument("--seeds", default=",".join(str(s) for s in DEFAULT_SEEDS))
    p.add_argument("--strategies", default=",".join(DEFAULT_STRATEGIES))
    p.add_argument("--directive", default=DEFAULT_DIRECTIVE)
    p.add_argument("--all-directives", action="store_true")
    p.add_argument("--waves", type=int, default=0, help="Stop after this wave (0 = victory cap)")
    p.add_argument("--frames", type=int, default=0, help="Hard frame cap per run (0 = default)")
    p.add_argument("--json", action="store_true", help="Print the full JSON report")
    p.add_argument("--list", action="store_true", help="List directives and strategies")
    args = p.parse_args(argv)

    if args.list:
        print("directives:", ", ".join(known_directives()))
        print("strategies:", ", ".join(DEFAULT_STRATEGIES))
        return 0

    seeds = parse_csv_ints(args.seeds)
    strategies = parse_csv_names(args.strategies)
    unknown = [name for name in strategies if name not in DEFAULT_STRATEGIES]
    if unknown:
        p.error(f"unknown strategies: {', '.join(unknown)}")
    directives = known_directives() if args.all_directives else [args.directive]
    reports = run_suite(
        seeds=seeds,
        directives=directives,
        strategies=strategies,
        max_waves=args.waves or None,
        max_frames=args.frames or None,
    )
    payload = summarize(reports)
    if args.json:
        print(json.dumps(payload, indent=2))
    else:
        print(format_summary(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
