"""Core benchmarking logic: timing statistics and repeated command runs.

Everything here is pure standard library so the package has no
third-party dependencies.
"""

from __future__ import annotations

import math
import statistics
import subprocess
import time
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Stats:
    """Timing statistics over a set of measured runs (seconds)."""

    count: int
    total: float
    minimum: float
    maximum: float
    mean: float
    median: float
    stdev: float
    p90: float
    p95: float
    p99: float


def percentile(sorted_values: list[float], q: float) -> float:
    """q-th percentile (0 <= q <= 100) by linear interpolation.

    ``sorted_values`` must already be sorted ascending. Uses the same
    linear-interpolation method as NumPy's default percentile.
    """
    if not sorted_values:
        raise ValueError("percentile() needs at least one value")
    if not 0.0 <= q <= 100.0:
        raise ValueError("q must be between 0 and 100")
    if len(sorted_values) == 1:
        return sorted_values[0]
    rank = (q / 100.0) * (len(sorted_values) - 1)
    low = math.floor(rank)
    high = math.ceil(rank)
    if low == high:
        return sorted_values[int(rank)]
    weight = rank - low
    return sorted_values[low] * (1.0 - weight) + sorted_values[high] * weight


def compute_stats(durations: list[float]) -> Stats:
    """Compute timing statistics for a list of durations in seconds."""
    if not durations:
        raise ValueError("compute_stats() needs at least one duration")
    ordered = sorted(durations)
    n = len(ordered)
    return Stats(
        count=n,
        total=sum(ordered),
        minimum=ordered[0],
        maximum=ordered[-1],
        mean=sum(ordered) / n,
        median=percentile(ordered, 50.0),
        stdev=statistics.stdev(ordered) if n >= 2 else 0.0,
        p90=percentile(ordered, 90.0),
        p95=percentile(ordered, 95.0),
        p99=percentile(ordered, 99.0),
    )


@dataclass(frozen=True)
class RunResult:
    """The outcome of a single execution of the benchmarked command."""

    returncode: int | None
    duration: float
    timed_out: bool = False


@dataclass
class BenchmarkResult:
    """The outcome of a whole benchmark: every run plus aggregate stats."""

    command: list[str]
    runs: list[RunResult] = field(default_factory=list)
    warmup_runs: int = 0
    timeouts: int = 0
    failures: int = 0

    @property
    def stats(self) -> Stats:
        """Statistics over the durations of the measured (non-warmup) runs."""
        return compute_stats([r.duration for r in self.runs])

    @property
    def all_succeeded(self) -> bool:
        """True when every measured run exited 0 without timing out."""
        return self.failures == 0 and self.timeouts == 0


def run_once(
    command: list[str],
    timeout: float | None = None,
    shell: bool = False,
) -> RunResult:
    """Run ``command`` once and time it with a monotonic clock.

    Raises FileNotFoundError when the executable does not exist.
    On timeout the process is killed and the run is marked timed out
    with ``returncode`` None.
    """
    start = time.perf_counter()
    try:
        if shell:
            proc = subprocess.run(
                " ".join(command),
                shell=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
        else:
            proc = subprocess.run(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
    except subprocess.TimeoutExpired:
        return RunResult(
            returncode=None,
            duration=time.perf_counter() - start,
            timed_out=True,
        )
    return RunResult(
        returncode=proc.returncode,
        duration=time.perf_counter() - start,
        timed_out=False,
    )


def benchmark(
    command: list[str],
    runs: int = 10,
    warmup: int = 0,
    timeout: float | None = None,
    shell: bool = False,
) -> BenchmarkResult:
    """Run ``command`` ``runs`` times (after ``warmup`` discarded runs).

    Warmup runs are executed but excluded from the statistics, so
    one-off costs (cold caches, interpreter start-up) do not skew the
    numbers.
    """
    if runs < 1:
        raise ValueError("runs must be at least 1")
    if warmup < 0:
        raise ValueError("warmup must be at least 0")
    if timeout is not None and timeout <= 0:
        raise ValueError("timeout must be positive")

    for _ in range(warmup):
        run_once(command, timeout=timeout, shell=shell)

    result = BenchmarkResult(command=list(command), warmup_runs=warmup)
    for _ in range(runs):
        run = run_once(command, timeout=timeout, shell=shell)
        result.runs.append(run)
        if run.timed_out:
            result.timeouts += 1
        elif run.returncode != 0:
            result.failures += 1
    return result
