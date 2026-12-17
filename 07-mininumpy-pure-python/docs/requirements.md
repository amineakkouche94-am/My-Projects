# Requirements — mininumpy-pure-python

Source: the course specification (Option A: no NumPy), as summarised in the companion book. R = met in this repository; the last column names the evidence.

| ID | Requirement | Status | Evidence |
|---|---|---|---|
| MNP-REQ-01 | Pure Python ≥ 3.10; NumPy never imported by the package; Matplotlib optional and only imported when drawing | R | `tests` import guard in `scripts/package_check.sh`; `grep numpy mininum/` empty |
| MNP-REQ-02 | `Array` = one flat row-major list + shape tuple; invariant `len(data) == prod(shape)` enforced at construction and protected afterwards | R | test_flat_storage, test_storage_invariant_is_protected, test_invalid_shape |
| MNP-REQ-03 | Indexing (integers, negatives, slices), `row`, `column`, `reshape` (with −1), `flatten`, `copy`, `mean(axis)`, strides | R | test_indexing, test_reshape_and_flatten, test_mean, test_general_dimensional_strides |
| MNP-REQ-04 | Element-wise + − × ÷, comparisons, absolute value; limited broadcasting (right-aligned, sizes equal or 1) | R | test_operations.py (8 tests) |
| MNP-REQ-05 | Search, sort (bubble, merge, quick), selection (quickselect, top-k), hash operations, prefix sums, sliding windows, with naive twins | R | test_algorithms.py (12 tests) |
| MNP-REQ-06 | Statistics: sum, min, max, mean, median (sort and selection), Welford variance and standard deviation (population and sample), argmin/argmax, count, unique, describe | R | test_statistics.py (7 tests) |
| MNP-REQ-07 | Linear algebra: dot, matrix add, transpose, matrix–vector, matmul in ijk / ikj / blocked order, identity, diagonal | R | test_linalg.py (9 tests) |
| MNP-REQ-08 | CSV load/save with clear errors; missing vs invalid values; drop, fill, filter, map, normalise, z-score | R | test_io.py (13 tests) |
| MNP-REQ-09 | Axis ranges and histogram counts computed by Mini NumPy; Matplotlib only draws | R | test_plot.py (11 tests) |
| MNP-REQ-10 | Integrated demo on the public-lighting dataset; numbers checked against the book | R | `results/demo/`, `results/book_check.md` (4 of 20 readings, see `examples/DATA.md`) |
| MNP-REQ-11 | Benchmark of naive vs optimised twins: fixed seeds, warm-up, median of 5, memory measured separately, CSV + log–log charts | R | `results/benchmark*/` |
| MNP-REQ-12 | Installable package (wheel), tests pass against the installed wheel | R | `results/package_check.txt` |
| MNP-REQ-13 | Test suite can detect faults | R | `results/mutation_check.txt` |
