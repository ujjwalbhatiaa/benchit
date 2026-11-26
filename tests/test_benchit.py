"""Tests for benchit. Standard library unittest only — no pytest needed.

Run:  python3 -m unittest discover -s tests -v
"""

import json
import math
import statistics
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from benchit.cli import main  # noqa: E402
from benchit.core import (  # noqa: E402
    benchmark,
    compute_stats,
    percentile,
    run_once,
)


class TestPercentile(unittest.TestCase):
    def test_single_value(self):
        self.assertEqual(percentile([2.5], 90.0), 2.5)

    def test_median_of_even_list(self):
        # [1, 2, 3, 4] -> rank 1.5 -> 2.5
        self.assertEqual(percentile([1.0, 2.0, 3.0, 4.0], 50.0), 2.5)

    def test_endpoints(self):
        values = [1.0, 2.0, 3.0, 4.0, 5.0]
        self.assertEqual(percentile(values, 0.0), 1.0)
        self.assertEqual(percentile(values, 100.0), 5.0)

    def test_p90_interpolation(self):
        # 10 values 1..10: rank 8.1 -> 9*0.9 + 10*0.1 = 9.1
        values = [float(i) for i in range(1, 11)]
        self.assertAlmostEqual(percentile(values, 90.0), 9.1)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            percentile([], 50.0)

    def test_bad_q_raises(self):
        with self.assertRaises(ValueError):
            percentile([1.0, 2.0], 101.0)


class TestComputeStats(unittest.TestCase):
    def test_known_values(self):
        durations = [0.1, 0.2, 0.3, 0.4, 0.5]
        stats = compute_stats(durations)
        self.assertEqual(stats.count, 5)
        self.assertAlmostEqual(stats.total, 1.5)
        self.assertAlmostEqual(stats.minimum, 0.1)
        self.assertAlmostEqual(stats.maximum, 0.5)
        self.assertAlmostEqual(stats.mean, 0.3)
        self.assertAlmostEqual(stats.median, 0.3)
        self.assertAlmostEqual(stats.stdev, statistics.stdev(durations))
        self.assertAlmostEqual(stats.p90, 0.46)
        self.assertAlmostEqual(stats.p95, 0.48)

    def test_single_value_stdev_zero(self):
        stats = compute_stats([0.42])
        self.assertEqual(stats.stdev, 0.0)
        self.assertEqual(stats.mean, 0.42)
        self.assertEqual(stats.median, 0.42)

    def test_unsorted_input(self):
        stats = compute_stats([0.5, 0.1, 0.3])
        self.assertEqual(stats.minimum, 0.1)
        self.assertEqual(stats.maximum, 0.5)
        self.assertEqual(stats.median, 0.3)

    def test_empty_raises(self):
        with self.assertRaises(ValueError):
            compute_stats([])


class TestRunOnce(unittest.TestCase):
    def test_true_succeeds(self):
        result = run_once(["true"])
        self.assertEqual(result.returncode, 0)
        self.assertFalse(result.timed_out)
        self.assertGreaterEqual(result.duration, 0.0)

    def test_false_fails(self):
        result = run_once(["false"])
        self.assertEqual(result.returncode, 1)
        self.assertFalse(result.timed_out)

    def test_missing_command_raises(self):
        with self.assertRaises(FileNotFoundError):
            run_once(["definitely-not-a-real-command-xyz"])

    def test_timeout(self):
        result = run_once(["sleep", "5"], timeout=0.2)
        self.assertTrue(result.timed_out)
        self.assertIsNone(result.returncode)
        self.assertLess(result.duration, 2.0)

    def test_shell_mode(self):
        result = run_once(["true", "|", "true"], shell=True)
        self.assertEqual(result.returncode, 0)


class TestBenchmark(unittest.TestCase):
    def test_runs_count_and_success(self):
        result = benchmark(["true"], runs=3, warmup=1)
        self.assertEqual(len(result.runs), 3)
        self.assertEqual(result.warmup_runs, 1)
        self.assertTrue(result.all_succeeded)
        self.assertEqual(result.failures, 0)
        self.assertEqual(result.timeouts, 0)
        self.assertEqual(result.stats.count, 3)

    def test_failures_counted(self):
        result = benchmark(["false"], runs=2)
        self.assertEqual(result.failures, 2)
        self.assertFalse(result.all_succeeded)

    def test_warmup_excluded_from_stats(self):
        result = benchmark(["true"], runs=2, warmup=5)
        self.assertEqual(result.stats.count, 2)

    def test_bad_runs_raises(self):
        with self.assertRaises(ValueError):
            benchmark(["true"], runs=0)

    def test_bad_timeout_raises(self):
        with self.assertRaises(ValueError):
            benchmark(["true"], runs=1, timeout=0)


class TestCli(unittest.TestCase):
    def _run_module(self, *args):
        return subprocess.run(
            [sys.executable, "-m", "benchit", *args],
            capture_output=True,
            text=True,
            cwd=str(Path(__file__).resolve().parents[1]),
        )

    def test_human_output_success(self):
        proc = self._run_module("-n", "2", "--", "true")
        self.assertEqual(proc.returncode, 0)
        self.assertIn("Runs:    2 timed", proc.stdout)
        self.assertIn("median", proc.stdout)
        self.assertIn("p95", proc.stdout)

    def test_failing_command_exit_code(self):
        proc = self._run_module("-n", "1", "--", "false")
        self.assertEqual(proc.returncode, 1)
        self.assertIn("FAILURES: 1", proc.stdout)

    def test_json_output(self):
        proc = self._run_module("-n", "2", "--json", "--", "true")
        self.assertEqual(proc.returncode, 0)
        payload = json.loads(proc.stdout)
        self.assertEqual(payload["command"], ["true"])
        self.assertEqual(len(payload["runs"]), 2)
        self.assertEqual(payload["stats_seconds"]["count"], 2)
        self.assertEqual(payload["failures"], 0)

    def test_missing_command(self):
        proc = self._run_module("-n", "1", "--", "definitely-not-a-real-command-xyz")
        self.assertEqual(proc.returncode, 2)
        self.assertIn("command not found", proc.stderr)

    def test_no_command_errors(self):
        proc = self._run_module("-n", "2")
        self.assertEqual(proc.returncode, 2)

    def test_main_returns_int(self):
        # main() called in-process, output suppressed by redirecting stdout.
        import io
        from contextlib import redirect_stdout

        with redirect_stdout(io.StringIO()):
            self.assertEqual(main(["-n", "1", "--", "true"]), 0)
            self.assertEqual(main(["-n", "1", "--", "false"]), 1)


if __name__ == "__main__":
    unittest.main()
