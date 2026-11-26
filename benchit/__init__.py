"""benchit — run a command N times and report timing statistics.

Dependency-free: Python standard library only.
"""

from .core import BenchmarkResult, RunResult, Stats, benchmark, compute_stats, run_once

__version__ = "1.0.0"
__all__ = [
    "BenchmarkResult",
    "RunResult",
    "Stats",
    "benchmark",
    "compute_stats",
    "run_once",
    "__version__",
]
