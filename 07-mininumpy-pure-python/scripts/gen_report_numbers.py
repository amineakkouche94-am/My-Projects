#!/usr/bin/env python3
"""Write report/generated_numbers.tex and report/*.txt excerpts from result files (no hand-typed numbers)."""
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
unit = (R / "unittest.txt").read_text()
tests = int(re.search(r"Ran (\d+) tests", unit).group(1))
assert unit.rstrip().endswith("OK"), "unit tests did not pass"
asserts = sum(len(re.findall(r"self\.assert", p.read_text())) for p in (ROOT / "tests").glob("test_*.py"))
mut = (R / "mutation_check.txt").read_text()
killed, total = map(int, re.search(r"killed (\d+) / (\d+)", mut).groups())
pkg = (R / "package_check.txt").read_text()
wheel_bytes = int(re.search(r"\((\d+) bytes\)", pkg).group(1))
pkg_tests = int(re.search(r"Ran (\d+) tests", pkg).group(1))
book = (R / "book_check.md").read_text()
bm, bmm, bnc = map(int, re.search(r"(\d+) match, (\d+) mismatch, (\d+) not computable", book).groups())
versions = re.findall(r"== python(3\.\d+)", (R / "python_versions.txt").read_text())
sp = {row["comparison"]: row for row in csv.DictReader(open(R / "speedups.csv"))}
full = {(r["family"], r["method"], int(r["size"])): float(r["median_seconds"])
        for r in csv.DictReader(open(R / "benchmark_full" / "benchmark_results.csv"))}
bench_console = (R / "benchmark_full" / "benchmark_console.txt").read_text()
bench_time = re.search(r"Total benchmark time: ([\d.]+) s", bench_console).group(1)


def s(label):
    return sp[label]["measured_speedup"]


out = {
    "TestCount": tests, "AssertCount": asserts, "MutKilled": killed, "MutTotal": total,
    "WheelBytes": f"\\num{{{wheel_bytes}}}", "PkgTests": pkg_tests, "BookMatch": bm, "BookMismatch": bmm,
    "BookNotComputable": bnc, "PyVersions": ", ".join(sorted(versions)),
    "SpPair": s("Pair sum, hash set"), "SpMoving": s("Moving sum, sliding window"), "SpSort": s("Sorting, merge vs bubble"),
    "SpDup": s("Duplicates, hash set"), "SpRange": s("Range sums, prefix sums"), "SpMat": s("Matrix product, ikj order"),
    "MergeMillion": f"{full[('sorting', 'merge_sort', 1000000)]:.2f}", "SortedMillion": f"{full[('sorting', 'python_sorted', 1000000)]:.2f}",
    "BlockedVsIkj": f"{full[('matrix_multiplication', 'blocked', 64)] / full[('matrix_multiplication', 'ikj', 64)]:.2f}",
    "NaiveMovingThousand": f"{full[('moving_sum', 'naive', 1000)]:.4f}", "NaiveMovingTenK": f"{full[('moving_sum', 'naive', 10000)]:.3f}",
    "BenchSeconds": bench_time,
}
(ROOT / "report" / "generated_numbers.tex").write_text("".join(f"\\newcommand{{\\{k}}}{{{v}}}\n" for k, v in out.items()))
demo = (R / "demo" / "demo_console.txt").read_text().splitlines()
keep = [l for l in demo if l.startswith(("Number of records", "Missing", "Valid", "Positive", "Meters", "Selected meter",
                                         "Moving", "Total consumption", "Population variance"))]
(ROOT / "report" / "demo_excerpt.txt").write_text("\n".join(keep) + "\n")
mut_lines = [l for l in mut.splitlines() if re.match(r"M\d+ ", l)]
(ROOT / "report" / "mutation_rows.tex").write_text("".join(
    "{} & \\texttt{{{}}} & {} & {}\\\\\n".format(
        l.split()[0], l.split()[2].replace("_", "\\_"),
        l.split(None, 3)[3].split("; failing:")[0].replace("_", "\\_").replace("&", "\\&"),
        l.split()[1]) for l in mut_lines))
print("\n".join(f"{k} = {v}" for k, v in out.items()))
