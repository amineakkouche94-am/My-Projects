# Companion-book update notes (book → this edition)

The book stays valid as an explanation of the design, the algorithms and the costs. When reading it beside **this**
repository, note the following.

## Line counts
| File | Book | Here | Note |
|---|---|---|---|
| pyproject.toml | 15 | 19 | adds build-system table and `plot` extra |
| mininum/__init__.py | 4 | 5 | adds `__version__` |
| mininum/array.py | 317 | 329 | `_FlatStorage` overrides each blocked method separately; docstring |
| mininum/operations.py | 98 | 97 | unused imports (`product`, `prod`) dropped |
| mininum/algorithms.py | 421 | 447 | docstrings on every function |
| mininum/statistics.py | 208 | 206 | |
| mininum/linalg.py | 126 | 129 | |
| mininum/io.py | 174 | 179 | |
| mininum/plot.py | 269 | 236 | two extra private helpers (`_clamp`, `_xy`); 7 helpers instead of 5 |
| examples/demo.py | 105 | 180 | split into `compute()` + `main()`; command-line options; handles partial data |
| benchmarks/benchmark.py | 202 | 196 | `--seed`, `--out-dir`, `--no-plots` options |
| tests/ (7 files) | 634 | 714 | same 73 method names |

Because the line numbers differ, the book's "lines 12–20" references point to the same *function*, not the same line.

## Behaviour differences that matter
| Topic | Book | Here |
|---|---|---|
| `_FlatStorage` errors | the test uses `assertRaises(TypeError)` for `append` | `TypeError` for every length change, `ValueError` for a wrong-length slice assignment (as the book's card says) |
| `_midpoint` | "without adding two huge values" | opposite signs: `(a+b)/2`; same sign: `a + (b−a)/2` (see DD-09) |
| `matmul_blocked` default block | not stated | `block_size=32`; the benchmark passes 16 like the book |
| `describe` keys | "8 statistics" | count, sum, mean, median, variance, std, min, max |
| demo | flat 6-step script, 20 real readings | `compute()` + `main()`, 4 readings present (see `examples/DATA.md`) |
| benchmark outputs | next to `benchmark.py` | default unchanged; `make benchmark` writes to `results/benchmark/` |

## Numbers in Part III
The speed-up bars (p. 39) and the demo results (p. 40–41) come from the original machine and the original data.
This repository's own measurements are in `results/` and in the report; compare ratios, not seconds.
