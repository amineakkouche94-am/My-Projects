# mininumpy-pure-python — Mini NumPy, an array library written by hand in pure Python

[![CI](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/07-mininumpy-pure-python.yml/badge.svg)](https://github.com/amineakkouche94-am/My-Projects/actions/workflows/07-mininumpy-pure-python.yml)

`mininum` is a small, educational NumPy-like library. It has an `Array` stored as one flat row-major list plus a
shape, element-wise arithmetic with broadcasting, search, sort and selection algorithms, hashing, prefix sums and
sliding windows, statistics with Welford's variance, three matrix-product loop orders, CSV cleaning, and chart
numbers for Matplotlib. NumPy is never imported. Every optimised algorithm has a naive twin as a reference, and the
benchmark measures the gain.

The project was written for the M1 programming course (option A: NumPy forbidden) and is documented in a 44-page
companion book. This 2026 edition is rebuilt from that book, adds fault injection, packaging checks and CI, and
reproduces the measurements the book reports ([history](docs/history.md)).

## Results (all produced in this project; see [`results/`](results/))

| Check | Result |
|---|---|
| Unit tests | **73 tests pass** (`python -m unittest discover -s tests -v`); same 73 method names as the book; 268 assertions |
| Python versions | 3.10, 3.11, 3.12, 3.13: all pass (1 renderer test skipped where Matplotlib is absent) |
| Fault injection | **10 / 10** injected faults detected by the suite |
| Packaging | wheel `mininum-1.0.0-py3-none-any.whl` builds, installs in a fresh venv, and the 73 tests pass against the installed copy; NumPy not imported |
| Agreement with the book | 17 checks match, 0 mismatch; 10 more need the full demo dataset ([`results/book_check.md`](results/book_check.md), [`examples/DATA.md`](examples/DATA.md)). Exact reproductions: `variance_naive(10¹² + {1..5}) = −134 217 728`, and 8 192 vs 4 352 `Array` index calls in `matmul` vs `matmul_ikj` at n = 16 |
| Benchmark (`--full`, this machine) | speed-ups over the naive twin: pair sum **243×** (n = 1 000), moving sum **101×** (n = 10⁴), duplicates **31×**, range sums **26×**, merge vs bubble sort **25×**, matrix ikj vs ijk **1.8×** (64 × 64) |

![speed-ups](docs/figures/fig_speedups.png)

The book's speed-ups (467×, 161×, 25×, 21×, 19×, 1.9×) were measured with the original code on another machine.
The same ordering and orders of magnitude are reproduced; the seconds are not comparable.

## Quick start
```bash
python -m pip install .            # or: pip install .[plot] for Matplotlib
python -m unittest discover -s tests -v
python examples/demo.py --save results/demo
python benchmarks/benchmark.py     # standard profile, about 1 min; --full adds n = 10^6 (about 3 min)
```
```python
from mininum import Array
a = Array([[1, 2, 3], [4, 5, 6]])
a.data, a.shape, a.strides          # [1, 2, 3, 4, 5, 6] (2, 3) (3, 1)
a[:, 1]                             # Array([2, 5], shape=(2,))   (a copy)
a + Array([10, 20, 30])             # broadcasting (2,3) + (3,)
a.mean(axis=0)                      # Array([2.5, 3.5, 4.5], shape=(3,))
```

## How it is organised
| Layer | File | What it does |
|---|---|---|
| foundation | `mininum/array.py` | `Array`: flat storage, `_FlatStorage` guard, indexing, slicing, reshape, `mean(axis)`, operators |
| engine | `mininum/operations.py` | `_apply`: one loop for 11 element-wise operations; broadcasting |
| toolkits | `mininum/algorithms.py`, `statistics.py`, `linalg.py` | 27 + 14 + 9 public functions |
| edges | `mininum/io.py`, `plot.py` | CSV in/out, missing vs invalid, scaling; axis ranges and histogram counts |
| users | `tests/`, `examples/demo.py`, `benchmarks/benchmark.py` | |

Read next: [`docs/architecture.md`](docs/architecture.md), [`docs/api.md`](docs/api.md) (generated from the code),
[`docs/design-decisions.md`](docs/design-decisions.md), [`docs/history.md`](docs/history.md),
[`docs/limitations.md`](docs/limitations.md) and the report in [`report/`](report/).

## Reproduce everything
```bash
make all              # tests, demo, book check, mutation check, wheel check, figures, manifest (about 1 min)
make benchmark-full   # about 3 min
make report           # LaTeX report (XeLaTeX)
```
CI: [`07-mininumpy-pure-python.yml`](../.github/workflows/07-mininumpy-pure-python.yml) runs the tests on Python 3.10–3.13.

## Licence
MIT (see `LICENSE`).
