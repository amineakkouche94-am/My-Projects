#!/usr/bin/env python3
"""Compare the demo's numbers with the values printed in the companion book.

Three kinds of check:
  BOOK_CONSISTENCY  the book's own numbers agree with each other (independent of any data file);
  DATA              a number computed by examples/demo.py from the bundled CSV equals the book's value;
  NOT_COMPUTABLE    the number needs readings that are missing from the bundled CSV.
With the complete 20-value CSV restored (python examples/demo.py --csv FULL.csv), every DATA check
should match; run this script with --csv FULL.csv to confirm.
Usage: check_against_book.py [--csv PATH] [--out results/book_check.md]
"""
import argparse
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "examples"))
import demo  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--csv", type=Path, default=ROOT / "examples" / "boumerdes_consumption.csv")
parser.add_argument("--out", type=Path, default=None)
options = parser.parse_args()
ref = json.loads((ROOT / "examples" / "book_reference_values.json").read_text())
r = demo.compute(options.csv)
complete = r["valid"] == ref["records"]
rows = []


def check(kind, name, expected, actual):
    if actual is None:
        status = "NOT_COMPUTABLE"
    elif isinstance(expected, float) or isinstance(actual, float):
        status = "MATCH" if math.isclose(float(expected), float(actual), rel_tol=0, abs_tol=0.005) else "MISMATCH"
    else:
        status = "MATCH" if expected == actual else "MISMATCH"
    rows.append((kind, name, expected, actual, status))


yt = ref["yearly_totals_kwh"]
check("BOOK_CONSISTENCY", "sum of yearly totals = total", ref["total_kwh"], sum(yt.values()))
check("BOOK_CONSISTENCY", "total / records = mean", ref["mean_kwh"], round(ref["total_kwh"] / ref["records"], 2))
check("BOOK_CONSISTENCY", "sqrt(Welford variance) = std", ref["std_kwh_rounded"],
      round(math.sqrt(float(ref["variance_welford_repr"])), 2))
z = (ref["flagged_reading"]["kwh"] - ref["mean_kwh"]) / math.sqrt(float(ref["variance_welford_repr"]))
check("BOOK_CONSISTENCY", "z of the flagged reading", ref["flagged_reading"]["z_rounded"], round(z, 2))
derived = [ref["flagged_reading"]["kwh"]]
for s in ref["selected_meter_moving_sum_w2"]:
    derived.append(s - derived[-1])
check("BOOK_CONSISTENCY", "moving sums + 2019 reading give the meter total", ref["largest_meter_total_kwh"], sum(derived))
check("BOOK_CONSISTENCY", "moving averages = moving sums / 2", ref["selected_meter_moving_average_w2"],
      [s / 2 for s in ref["selected_meter_moving_sum_w2"]])
check("BOOK_CONSISTENCY", "histogram counts sum to the records", ref["records"], sum(ref["histogram_counts_6_bins"]))

# Library behaviour the book reports as measured on the original code (independent of the CSV).
from mininum import Array, linalg, statistics  # noqa: E402

offset = [1e12 + k for k in range(1, 6)]
check("LIBRARY", "variance_naive(1e12 + {1..5}) (book p. 24)", -134217728.0, statistics.variance_naive(offset))
check("LIBRARY", "variance(1e12 + {1..5}) (book p. 24)", 2.0, statistics.variance(offset))
calls = {"n": 0}
original_getitem = Array.__getitem__


def counting_getitem(self, key):
    calls["n"] += 1
    return original_getitem(self, key)


Array.__getitem__ = counting_getitem
square = [[1] * 16 for _ in range(16)]
for name, function, expected in (("matmul", linalg.matmul, 8192), ("matmul_ikj", linalg.matmul_ikj, 4352)):
    a, b = Array(square), Array(square)
    calls["n"] = 0
    function(a, b)
    check("LIBRARY", f"Array index calls in {name}, n = 16 (book p. 27)", expected, calls["n"])
Array.__getitem__ = original_getitem

# DATA checks: the four EP ENTREE O/AISSA readings were derived from the book's printed values, so the
# first five DATA rows confirm that the derivation and the pipeline are consistent; they are not an
# independent validation of the original data.
check("DATA", "selected meter readings 2019-2022 (derived)", derived, r["selected_values"] or None)
check("DATA", "selected meter total", ref["largest_meter_total_kwh"], r["meter_totals"].get(ref["selected_meter"]))
ma = r.get("moving_average")
check("DATA", "moving average, window 2", ref["selected_meter_moving_average_w2"], ma[0] if ma else None)
ms = r.get("moving_sum")
check("DATA", "moving sum, window 2", ref["selected_meter_moving_sum_w2"], ms[0] if ms else None)
check("DATA", "meter order", ref["meter_order_in_bar_chart"], r["meters_listed"])
check("DATA", "records in the file", ref["records"], r["records"])
d = r.get("describe") if complete else None
check("DATA", "missing values", ref["missing"], r["missing"] if complete else None)
check("DATA", "total kWh", ref["total_kwh"], d["sum"] if d else None)
check("DATA", "mean kWh", ref["mean_kwh"], d["mean"] if d else None)
check("DATA", "median kWh", ref["median_kwh"], d["median"] if d else None)
check("DATA", "std kWh", ref["std_kwh_rounded"], d["std"] if d else None)
check("DATA", "Welford variance (repr)", ref["variance_welford_repr"], repr(r["variance_welford"]) if complete else None)
check("DATA", "naive variance (repr)", ref["variance_naive_repr"], repr(r["variance_naive"]) if complete else None)
check("DATA", "yearly totals", {int(k): v for k, v in yt.items()}, r["yearly_totals"] if complete else None)
check("DATA", "histogram counts, 6 bins", ref["histogram_counts_6_bins"],
      list(r["histogram"][1].data) if complete else None)
check("DATA", "largest meter", ref["largest_meter"],
      max(r["meter_totals"], key=r["meter_totals"].get) if complete else None)

lines = [f"# Demo numbers versus the companion book ({options.csv.name})", "",
         f"Valid readings in the file: {r['valid']} of {ref['records']}.", "",
         "| Kind | Quantity | Book | This run | Status |", "|---|---|---|---|---|"]
lines += [f"| {k} | {n} | `{e}` | `{a}` | {s} |" for k, n, e, a, s in rows]
lines.insert(4, "LIBRARY rows reproduce measurements the book reports for the original code; DATA rows for the "
                "selected meter are consistency checks of values derived from the book (not independent).")
lines.insert(5, "")
counts = {s: sum(1 for row in rows if row[4] == s) for s in ("MATCH", "MISMATCH", "NOT_COMPUTABLE")}
lines += ["", f"Summary: {counts['MATCH']} match, {counts['MISMATCH']} mismatch, {counts['NOT_COMPUTABLE']} not computable."]
text = "\n".join(lines) + "\n"
if options.out:
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(text)
print(text)
sys.exit(1 if counts["MISMATCH"] else 0)
