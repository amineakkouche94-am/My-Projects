# Verification plan — mininumpy-pure-python

| ID | What | How | Evidence | Status |
|---|---|---|---|---|
| MNP-T-01 | Unit behaviour of every public function | 73 unittest methods in 7 classes, names as in the book (p. 36–37) | `results/unittest.txt` | pass |
| MNP-T-02 | Fast twins equal naive twins | random inputs with fixed seeds (sorting ×30, windows/pairs/range sums ×20, unique ×30) | test_sort_property, test_naive_and_optimized_pairs, test_three_duplicate_detection_strategies_agree | pass |
| MNP-T-03 | Complexity claims that can be observed | instrumented sequences: binary search on 1 024 items reads ≤ 11 elements; `range_sum` reads exactly 2 and never iterates | test_binary_search_uses_logarithmic_indexing, test_range_sum_uses_constant_time_indexing | pass |
| MNP-T-04 | Numerical stability and extremes | Welford vs direct formula at 10¹² offset; ±10³⁰⁸; subnormal and largest-float histogram ranges; 10¹⁰⁰⁰ integers refused | test_statistics, test_plot, test_io | pass |
| MNP-T-05 | The suite can fail | 10 injected faults, one at a time (`scripts/mutation_check.py`) | `results/mutation_check.txt` | pass |
| MNP-T-06 | Installable package | build wheel, install into a fresh venv without the source tree on the path, run all 73 tests against the installed package, check that NumPy is not imported | `results/package_check.txt` | pass |
| MNP-T-07 | Demo runs end to end | `python examples/demo.py`: console + 4 charts | `results/demo/` | pass |
| MNP-T-08 | Agreement with the book | `scripts/check_against_book.py`: book self-consistency, library reproductions, data checks | `results/book_check.md` | 17 match, 0 mismatch |
| MNP-T-09 | Performance comparison | `benchmarks/benchmark.py` standard and `--full`: warm-up, median of 5, tracemalloc peak in a separate run, seeds 2026+ | `results/benchmark/`, `results/benchmark_full/` | pass (ratios compared) |

Counting rule (V4 instruction): the reported test count is the number of `test_` methods discovered by
`python -m unittest discover -s tests`. Assertions are counted separately (`self.assert…` calls: 268).
No test was written only to reach a target number; every method checks the behaviour its book description names.
