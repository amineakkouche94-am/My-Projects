"""Naive versus optimised twins: timing (median of repeated runs after a warm-up) and peak memory.

Standard profile: n = 10^2 ... 10^5. --full adds n = 10^6 for the fast methods (several minutes).
Slow twins stop early on purpose (they would run for hours at large n).
Usage: python benchmarks/benchmark.py [--full] [--repetitions 5] [--seed 2026] [--out-dir DIR] [--no-plots]
"""
import argparse
import csv
import platform
import random
import statistics
import sys
import time
import tracemalloc
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent))

from mininum import Array  # noqa: E402
from mininum.algorithms import (bubble_sort, merge_sort, moving_sum, moving_sum_naive, pair_sum,  # noqa: E402
                                pair_sum_naive, quicksort, range_sums, range_sums_naive, unique,
                                unique_naive, unique_sorted)
from mininum.linalg import matmul, matmul_blocked, matmul_ikj  # noqa: E402

FIELDS = ["family", "method", "size", "median_seconds", "peak_bytes", "repetitions"]


def measure(function, repetitions):
    function()                                  # warm-up, not timed
    durations = []
    for _run in range(repetitions):
        start = time.perf_counter()
        function()
        durations.append(time.perf_counter() - start)
    tracemalloc.start()                         # memory in a separate run: tracing slows Python down
    function()
    _current, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    return statistics.median(durations), peak


def input_sizes(full):
    sizes = [10 ** 2, 10 ** 3, 10 ** 4, 10 ** 5]
    if full:
        sizes.append(10 ** 6)
    return sizes


def add_record(records, family, name, size, function, repetitions):
    duration, peak = measure(function, repetitions)
    record = {"family": family, "method": name, "size": size, "median_seconds": f"{duration:.6g}",
              "peak_bytes": peak, "repetitions": repetitions}
    records.append(record)
    print(f"{family},{name},{size},{duration:.6g},{peak},{repetitions}", flush=True)


def benchmark_sorting(records, full, repetitions, seed):
    for size in input_sizes(full):
        generator = random.Random(seed + size)
        values = [generator.randint(0, 10 * size) for _ in range(size)]
        methods = [("merge_sort", lambda: merge_sort(values)), ("python_sorted", lambda: sorted(values))]
        if size <= 10 ** 5:
            methods.append(("quicksort", lambda: quicksort(values)))
        if size <= 10 ** 3:
            methods.append(("bubble_sort", lambda: bubble_sort(values)))
        for name, function in methods:
            add_record(records, "sorting", name, size, function, repetitions)


def benchmark_unique(records, full, repetitions, seed):
    for size in input_sizes(full):
        generator = random.Random(seed + 1 + size)
        values = [generator.randint(0, size // 2) for _ in range(size)]
        add_record(records, "duplicates", "hash_set", size, lambda: unique(values), repetitions)
        add_record(records, "duplicates", "sort_scan", size, lambda: unique_sorted(values), repetitions)
        if size <= 10 ** 3:
            add_record(records, "duplicates", "naive", size, lambda: unique_naive(values), repetitions)


def benchmark_pair_sum(records, full, repetitions, seed):
    for size in input_sizes(full):
        generator = random.Random(seed + 2 + size)
        values = [generator.randint(0, 10 * size) for _ in range(size)]
        target = -1                                     # never found: worst case for both methods
        add_record(records, "pair_sum", "hash_set", size, lambda: pair_sum(values, target), repetitions)
        if size <= 10 ** 3:
            add_record(records, "pair_sum", "naive", size, lambda: pair_sum_naive(values, target), repetitions)


def benchmark_moving_sum(records, full, repetitions, seed):
    for size in input_sizes(full):
        generator = random.Random(seed + 3 + size)
        values = [generator.randint(-100, 100) for _ in range(size)]
        window = size // 10
        add_record(records, "moving_sum", "sliding", size, lambda: moving_sum(values, window), repetitions)
        if size <= 10 ** 4:
            add_record(records, "moving_sum", "naive", size, lambda: moving_sum_naive(values, window), repetitions)


def benchmark_range_sums(records, full, repetitions, seed):
    for size in input_sizes(full):
        generator = random.Random(seed + 4 + size)
        values = [generator.randint(-100, 100) for _ in range(size)]
        query_count = min(size, 10_000)
        length = size // 2
        queries = []
        for _ in range(query_count):
            left = generator.randint(0, size - length)
            queries.append((left, left + length))
        add_record(records, "range_sums", "prefix", size, lambda: range_sums(values, queries), repetitions)
        if size <= 10 ** 3:
            add_record(records, "range_sums", "naive", size, lambda: range_sums_naive(values, queries), repetitions)


def benchmark_matrix_multiplication(records, full, repetitions, seed):
    for size in (16, 32, 64):
        generator = random.Random(seed + 5 + size)
        a = Array([[generator.randint(-9, 9) for _ in range(size)] for _ in range(size)])
        b = Array([[generator.randint(-9, 9) for _ in range(size)] for _ in range(size)])
        for name, function in (("ijk", lambda: matmul(a, b)), ("ikj", lambda: matmul_ikj(a, b)),
                               ("blocked", lambda: matmul_blocked(a, b, block_size=16))):
            add_record(records, "matrix_multiplication", name, size, function, repetitions)


def save_results(records, out_dir):
    path = out_dir / "benchmark_results.csv"
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(records)
    return path


def plot_results(records, out_dir):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise ImportError("Plotting the benchmark needs Matplotlib: pip install matplotlib") from error
    paths = []
    for family in sorted(set(record["family"] for record in records)):
        figure, axis = plt.subplots(figsize=(5.5, 4))
        rows = [record for record in records if record["family"] == family]
        for method in dict.fromkeys(record["method"] for record in rows):
            points = [(record["size"], float(record["median_seconds"])) for record in rows if record["method"] == method]
            axis.plot([p[0] for p in points], [p[1] for p in points], marker="o", linewidth=1.5, label=method)
        axis.set_title(f"Runtime comparison: {family}")
        axis.set_xlabel("input size n (matrix: side)")
        axis.set_ylabel("median seconds")
        axis.set_xscale("log")
        axis.set_yscale("log")
        axis.legend(frameon=False)
        axis.grid(True, which="major", alpha=0.3)
        output = out_dir / f"benchmark_{family}.png"
        figure.tight_layout()
        figure.savefig(output, dpi=160)
        plt.close(figure)
        paths.append(output)
    return paths


def main():
    parser = argparse.ArgumentParser(description="Mini NumPy naive-versus-optimised benchmark")
    parser.add_argument("--full", action="store_true", help="add n = 10^6 for the fast methods")
    parser.add_argument("--repetitions", type=int, default=5)
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--out-dir", type=Path, default=ROOT)
    parser.add_argument("--no-plots", action="store_true")
    options = parser.parse_args()
    if options.repetitions < 1:
        parser.error("--repetitions must be at least 1")
    options.out_dir.mkdir(parents=True, exist_ok=True)
    print("Python:", platform.python_version(), platform.python_implementation())
    print("Platform:", platform.platform())
    print("Processor:", platform.processor() or platform.machine())
    print(f"Profile: {'full' if options.full else 'standard'}; repetitions: {options.repetitions} "
          f"(median, after 1 warm-up); seed: {options.seed}")
    print(",".join(FIELDS))
    records = []
    started = time.perf_counter()
    for family in (benchmark_sorting, benchmark_unique, benchmark_pair_sum, benchmark_moving_sum,
                   benchmark_range_sums, benchmark_matrix_multiplication):
        family(records, options.full, options.repetitions, options.seed)
    csv_path = save_results(records, options.out_dir)
    print(f"Total benchmark time: {time.perf_counter() - started:.1f} s")
    print("CSV:", csv_path.name)
    if not options.no_plots:
        for path in plot_results(records, options.out_dir):
            print("Chart:", path.name)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
