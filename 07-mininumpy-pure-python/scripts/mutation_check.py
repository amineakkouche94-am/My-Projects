#!/usr/bin/env python3
"""Fault injection: copy the package and tests to a temporary folder, inject one fault at a time, and
check that the unittest suite fails. A suite that cannot fail proves nothing."""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MUTANTS = [
    ("M1", "array.py", "result = result * size + index", "result = result + index * size",
     "address formula: Horner step replaced by a wrong weighting"),
    ("M2", "array.py", 'raise TypeError("Array storage has a fixed length: append is not allowed")', "super().append(value)",
     "storage invariant: append no longer blocked"),
    ("M3", "operations.py", "elif size_a == 1:", "elif size_a == 0:", "broadcasting: size-1 stretch on the left operand lost"),
    ("M4", "algorithms.py", "current += values[index] - values[index - window]",
     "current += values[index] - values[index - window + 1]", "sliding window: wrong value leaves the window"),
    ("M5", "algorithms.py", "        if needed in seen:\n            return (needed, value)\n        seen.add(value)",
     "        seen.add(value)\n        if needed in seen:\n            return (needed, value)", "pair_sum: a value can pair with itself"),
    ("M6", "statistics.py", "total += difference * (value - current_mean)", "total += difference * difference",
     "Welford update: uses the old deviation twice"),
    ("M7", "statistics.py", "    return _midpoint(values[middle - 1], values[middle])", "    return values[middle]",
     "even-length median: upper middle returned"),
    ("M8", "io.py", '    if text == "":\n        return None', '    if text == "":\n        return text',
     "CSV: blank field no longer read as missing"),
    ("M9", "plot.py", "if abs(position - nearest) <= 8 * math.ulp(float(max(1, nearest))):", "if False:",
     "histogram: rounding snap removed"),
    ("M10", "linalg.py", "result[row * columns + column] += value * b[index, column]\n    return Array(result, (rows, columns))\n\n\ndef matmul_blocked",
     "result[column * rows + row] += value * b[index, column]\n    return Array(result, (rows, columns))\n\n\ndef matmul_blocked",
     "matmul_ikj: result stored transposed"),
]


def run_suite(folder):
    return subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tests"], cwd=folder,
                          capture_output=True, text=True, timeout=300)


def main():
    lines = ["Mutation check: each injected fault must make the unittest suite fail.", ""]
    killed = 0
    with tempfile.TemporaryDirectory() as base:
        clean = Path(base) / "clean"
        shutil.copytree(ROOT / "mininum", clean / "mininum")
        shutil.copytree(ROOT / "tests", clean / "tests")
        baseline = run_suite(clean)
        lines.append(f"baseline (no fault): {'pass' if baseline.returncode == 0 else 'FAIL'}")
        if baseline.returncode != 0:
            print("\n".join(lines) + "\n" + baseline.stderr[-2000:])
            return 1
        for name, file_name, old, new, description in MUTANTS:
            work = Path(base) / name
            shutil.copytree(clean, work, ignore=shutil.ignore_patterns("__pycache__"))
            target = work / "mininum" / file_name
            source = target.read_text()
            if source.count(old) != 1:
                lines.append(f"{name}: pattern not found exactly once in {file_name} (mutant invalid)")
                continue
            target.write_text(source.replace(old, new))
            result = run_suite(work)
            failed_tests = [l.split(" (")[0].replace("FAIL: ", "").replace("ERROR: ", "")
                            for l in result.stderr.splitlines() if l.startswith(("FAIL:", "ERROR:"))]
            status = "KILLED" if result.returncode != 0 else "SURVIVED"
            killed += status == "KILLED"
            lines.append(f"{name} {status:8s} {file_name:14s} {description}; failing: {', '.join(failed_tests) or '-'}")
    lines += ["", f"killed {killed} / {len(MUTANTS)}"]
    print("\n".join(lines))
    return 0 if killed == len(MUTANTS) else 1


if __name__ == "__main__":
    raise SystemExit(main())
