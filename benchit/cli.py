"""Command-line interface for benchit."""

from __future__ import annotations

import argparse
import json
import sys

from .core import benchmark


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="benchit",
        description=(
            "Run a command N times and report timing statistics "
            "(min, max, mean, median, stdev, p90, p95, p99)."
        ),
    )
    parser.add_argument(
        "-n",
        "--runs",
        type=int,
        default=10,
        metavar="N",
        help="number of timed runs (default: 10)",
    )
    parser.add_argument(
        "-w",
        "--warmup",
        type=int,
        default=0,
        metavar="N",
        help="untimed warmup runs before timing starts (default: 0)",
    )
    parser.add_argument(
        "-t",
        "--timeout",
        type=float,
        default=None,
        metavar="SECONDS",
        help="kill a run that takes longer than SECONDS",
    )
    parser.add_argument(
        "-s",
        "--shell",
        action="store_true",
        help="run the command through the shell (allows pipes, redirects)",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="print the full result as JSON instead of a table",
    )
    parser.add_argument(
        "command",
        nargs=argparse.REMAINDER,
        help="command to benchmark, e.g. benchit -n 5 -- python -c 'pass'",
    )
    return parser


def _format_seconds(value: float) -> str:
    """Human-friendly duration: ms below one second, s above."""
    if value < 1.0:
        return f"{value * 1000:.2f} ms"
    return f"{value:.3f} s"


def _print_human(result) -> None:
    stats = result.stats
    print(f"Command: {' '.join(result.command)}")
    print(f"Runs:    {stats.count} timed"
          + (f" (+ {result.warmup_runs} warmup)" if result.warmup_runs else ""))
    print()
    print(f"  {'run':>4}  {'time':>12}  {'exit':>5}")
    for i, run in enumerate(result.runs, start=1):
        exit_text = "timeout" if run.timed_out else str(run.returncode)
        print(f"  {i:>4}  {_format_seconds(run.duration):>12}  {exit_text:>5}")
    print()
    print("Summary:")
    print(f"  total    {_format_seconds(stats.total)}")
    print(f"  min      {_format_seconds(stats.minimum)}")
    print(f"  max      {_format_seconds(stats.maximum)}")
    print(f"  mean     {_format_seconds(stats.mean)}")
    print(f"  median   {_format_seconds(stats.median)}")
    print(f"  stdev    {_format_seconds(stats.stdev)}")
    print(f"  p90      {_format_seconds(stats.p90)}")
    print(f"  p95      {_format_seconds(stats.p95)}")
    print(f"  p99      {_format_seconds(stats.p99)}")
    if result.timeouts:
        print(f"  TIMEOUTS: {result.timeouts} run(s) exceeded the timeout")
    if result.failures:
        print(f"  FAILURES: {result.failures} run(s) exited non-zero")


def _print_json(result) -> None:
    stats = result.stats
    payload = {
        "command": result.command,
        "warmup_runs": result.warmup_runs,
        "runs": [
            {
                "duration_seconds": run.duration,
                "returncode": run.returncode,
                "timed_out": run.timed_out,
            }
            for run in result.runs
        ],
        "stats_seconds": {
            "count": stats.count,
            "total": stats.total,
            "min": stats.minimum,
            "max": stats.maximum,
            "mean": stats.mean,
            "median": stats.median,
            "stdev": stats.stdev,
            "p90": stats.p90,
            "p95": stats.p95,
            "p99": stats.p99,
        },
        "timeouts": result.timeouts,
        "failures": result.failures,
    }
    print(json.dumps(payload, indent=2))


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    command = [c for c in args.command if c != "--"]
    if not command:
        parser.error("no command given to benchmark")

    if args.runs < 1:
        parser.error("--runs must be at least 1")
    if args.warmup < 0:
        parser.error("--warmup must be at least 0")
    if args.timeout is not None and args.timeout <= 0:
        parser.error("--timeout must be positive")

    try:
        result = benchmark(
            command,
            runs=args.runs,
            warmup=args.warmup,
            timeout=args.timeout,
            shell=args.shell,
        )
    except FileNotFoundError:
        print(f"benchit: command not found: {command[0]}", file=sys.stderr)
        return 2

    if args.json:
        _print_json(result)
    else:
        _print_human(result)

    return 0 if result.all_succeeded else 1


if __name__ == "__main__":
    raise SystemExit(main())
