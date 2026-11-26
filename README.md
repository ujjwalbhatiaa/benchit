# benchit

Run a command N times and report timing statistics — min, max, mean, median, standard deviation, p90, p95, p99. Dependency-free: Python standard library only.

## Why

`time` tells you how long one run took. When you are comparing two implementations, tuning a script, or checking whether a change actually made something faster, one run is noise. `benchit` runs the command repeatedly (with optional warmup runs that do not count) and gives you the distribution, so you can tell a real speedup from luck.

## Install

Requires Python 3.10+.

```bash
git clone https://github.com/ujjwalbhatiaa/benchit.git
cd benchit
pip install .
```

Or run it without installing:

```bash
python -m benchit -n 5 -- python -c "pass"
```

## Usage

```bash
benchit [-n RUNS] [-w WARMUP] [-t TIMEOUT] [-s] [--json] [--] command...
```

Options:

- `-n, --runs N` — number of timed runs (default 10)
- `-w, --warmup N` — untimed warmup runs first, excluded from the stats (default 0)
- `-t, --timeout SECONDS` — kill any run that takes longer
- `-s, --shell` — run the command through the shell (pipes and redirects work)
- `--json` — print the full result as JSON instead of a table

## Examples

```bash
# How long does the test suite really take?
benchit -n 5 -- python -m unittest discover -s tests

# Warm up first, then time 20 runs
benchit -n 20 -w 3 -- python -c "import json; json.loads('{\"a\": 1}')"

# Pipe through the shell, JSON output for scripting
benchit -n 10 -s --json -- "cat bigfile.txt | wc -l"

# Compare two approaches
benchit -n 10 -- python -c "[x*x for x in range(10000)]"
benchit -n 10 -- python -c "list(map(lambda x: x*x, range(10000)))"
```

Example output:

```
Command: python -c pass
Runs:    5 timed

   run          time   exit
     1      24.10 ms      0
     2      23.85 ms      0
     3      24.02 ms      0
     4      23.91 ms      0
     5      24.20 ms      0

Summary:
  total    120.08 ms
  min      23.85 ms
  max      24.20 ms
  mean     24.02 ms
  median   24.02 ms
  stdev    0.14 ms
  p90      24.16 ms
  p95      24.18 ms
  p99      24.20 ms
```

Exit code: `0` when every timed run exits 0, `1` when any run fails or times out, `2` for usage errors (including a command that does not exist).

## How it works

- Each run is timed with `time.perf_counter()` (a monotonic clock) around a `subprocess.run` call, with stdout/stderr discarded so output does not affect timing.
- Percentiles use linear interpolation (the same method as NumPy's default).
- Standard deviation is the sample standard deviation; a single run reports 0.
- Warmup runs execute the command but are excluded from every statistic.

## Tests

Standard library `unittest` only — no test dependencies to install:

```bash
python -m unittest discover -s tests -v
```

## License

MIT — see `LICENSE`.
