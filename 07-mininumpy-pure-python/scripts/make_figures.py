#!/usr/bin/env python3
"""Report figures from real outputs.

docs/figures/fig_speedups.png       measured speed-ups (results/benchmark_full) next to the book's values
docs/figures/fig_runtime_loglog.png runtime against n, log-log, six families (results/benchmark_full)
docs/figures/fig_welford.png        variance error against offset, direct formula vs Welford (computed here)
results/speedups.csv                the table behind fig_speedups
"""
import csv
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
import plot_style as ps  # noqa: E402
from mininum import statistics as st  # noqa: E402

ps.apply()
import matplotlib.pyplot as plt  # noqa: E402

FIG = ROOT / "docs" / "figures"
FIG.mkdir(parents=True, exist_ok=True)
rows = list(csv.DictReader(open(ROOT / "results" / "benchmark_full" / "benchmark_results.csv")))
T = {(r["family"], r["method"], int(r["size"])): float(r["median_seconds"]) for r in rows}

PAIRS = [  # label, family, slow, fast, n, book speed-up (p. 39)
    ("Pair sum, hash set", "pair_sum", "naive", "hash_set", 1000, 467),
    ("Moving sum, sliding window", "moving_sum", "naive", "sliding", 10000, 161),
    ("Sorting, merge vs bubble", "sorting", "bubble_sort", "merge_sort", 1000, 25),
    ("Duplicates, hash set", "duplicates", "naive", "hash_set", 1000, 21),
    ("Range sums, prefix sums", "range_sums", "naive", "prefix", 1000, 19),
    ("Matrix product, ikj order", "matrix_multiplication", "ijk", "ikj", 64, 1.9),
]
table = []
for label, family, slow, fast, n, book in PAIRS:
    measured = T[(family, slow, n)] / T[(family, fast, n)]
    table.append({"comparison": label, "n": n, "slow_s": T[(family, slow, n)], "fast_s": T[(family, fast, n)],
                  "measured_speedup": round(measured, 1), "book_speedup": book})
with open(ROOT / "results" / "speedups.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(table[0]))
    writer.writeheader()
    writer.writerows(table)

fig, ax = plt.subplots(figsize=(6.4, 3.2))
y = list(range(len(table)))[::-1]
h = 0.36
ax.barh([v + h / 2 for v in y], [r["measured_speedup"] for r in table], height=h - 0.04, color=ps.SERIES[0],
        label="measured here (median of 5)")
ax.barh([v - h / 2 for v in y], [r["book_speedup"] for r in table], height=h - 0.04, color=ps.SERIES[1],
        label="printed in the book (original code, other machine)")
for v, r in zip(y, table):
    ax.text(r["measured_speedup"] * 1.08, v + h / 2, f"{r['measured_speedup']:g}×", va="center", fontsize=7.5, color=ps.INK)
    ax.text(r["book_speedup"] * 1.08, v - h / 2, f"{r['book_speedup']:g}×", va="center", fontsize=7.5, color=ps.INK_SOFT)
ax.set_yticks(y)
ax.set_yticklabels([f"{r['comparison']} (n = {r['n']:,})".replace(",", "\u2009").replace("\u2009 ", ", ")
                    for r in table])
ax.set_xscale("log")
ax.set_xlim(1, 2000)
ax.set_xlabel("times faster than the naive twin (log scale)")
ax.grid(axis="y", visible=False)
ax.legend(loc="lower right")
ax.set_title("Speed-up of each optimised twin over its naive twin")
ps.save(fig, FIG / "fig_speedups.png")

FAMILIES = [("sorting", "Sorting", [("bubble_sort", 1, "bubble"), ("merge_sort", 0, "merge"), ("quicksort", 2, "quick"),
                                    ("python_sorted", None, "Python sorted")]),
            ("duplicates", "Duplicates", [("naive", 1, "naive"), ("sort_scan", 2, "sort + scan"), ("hash_set", 0, "hash set")]),
            ("pair_sum", "Pair sum", [("naive", 1, "naive"), ("hash_set", 0, "hash set")]),
            ("moving_sum", "Moving sum", [("naive", 1, "naive"), ("sliding", 0, "sliding")]),
            ("range_sums", "Range sums", [("naive", 1, "naive"), ("prefix", 0, "prefix")]),
            ("matrix_multiplication", "Matrix product", [("ijk", 1, "ijk"), ("ikj", 0, "ikj"), ("blocked", 2, "blocked (16)")])]
fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.6))
for ax, (family, title, methods) in zip(axes.flat, FAMILIES):
    for method, colour, label in methods:
        pts = sorted((s, t) for (f, m, s), t in T.items() if f == family and m == method)
        style = dict(color=ps.NEUTRAL, linestyle="--", linewidth=1.4) if colour is None else dict(color=ps.SERIES[colour])
        ax.plot([p[0] for p in pts], [p[1] for p in pts], marker="o", markersize=3.5, label=label, **style)
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_title(title, fontsize=9)
    ax.legend(fontsize=6.5, loc="lower right" if family == "sorting" else "upper left")
    ax.tick_params(labelsize=7)
    if family == "matrix_multiplication":
        ax.set_xticks([16, 32, 64])
        ax.set_xticklabels(["16", "32", "64"])
        ax.minorticks_off()
for ax in axes[1]:
    ax.set_xlabel("input size n (matrix: side)", fontsize=8)
for ax in axes[:, 0]:
    ax.set_ylabel("median seconds", fontsize=8)
fig.tight_layout()
ps.save(fig, FIG / "fig_runtime_loglog.png")

offsets = [10.0 ** k for k in range(0, 16)]
naive_err, welford_err = [], []
for offset in offsets:
    data = [offset + k for k in range(1, 6)]
    naive_err.append(abs(st.variance_naive(data) - 2.0) / 2.0)
    welford_err.append(abs(st.variance(data) - 2.0) / 2.0)
FLOOR = 1e-17
fig, ax = plt.subplots(figsize=(6.0, 2.9))
ax.plot(offsets, [max(e, FLOOR) for e in naive_err], marker="o", color=ps.SERIES[1], label="direct formula E[x²] − E[x]²")
ax.plot(offsets, [max(e, FLOOR) for e in welford_err], marker="s", color=ps.SERIES[0], label="Welford (one pass)")
ax.set_xscale("log")
ax.set_yscale("log")
ax.set_ylim(FLOOR / 3, 1e10)
ax.axhline(1.0, color=ps.NEUTRAL, linewidth=0.8, linestyle=":")
ax.text(1.5, 1.6, "100 % error", fontsize=7, color=ps.INK_SOFT)
ax.set_xlabel("offset c in data c + {1, 2, 3, 4, 5}  (true variance 2)")
ax.set_ylabel("relative error")
ax.set_title("Variance error: exact zeros are drawn at 10⁻¹⁷")
ax.legend(loc="center left")
ps.save(fig, FIG / "fig_welford.png")
print("figures written; speed-ups:", [(r["comparison"], r["measured_speedup"]) for r in table])
