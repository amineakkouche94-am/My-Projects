# Architecture — mininumpy-pure-python

```
 USERS        tests/ (73)          examples/demo.py          benchmarks/benchmark.py
 FRONT DOOR   mininum/__init__.py  → exports Array + the 7 modules
 EDGES        io.py  (CSV, missing/invalid, scaling)        plot.py (axis ranges, histogram counts; Matplotlib draws)
 TOOLKITS     algorithms.py         statistics.py            linalg.py
 ENGINE       operations.py  (_apply: one loop for 11 element-wise operations, broadcasting)
 FOUNDATION   array.py  (Array = flat list + shape; _FlatStorage; indexing; mean(axis); operators)
```
Every arrow is "imports from", and every arrow points down, with one exception: `array.py` needs `operations.py` for
its operators and `io.py` for `from_csv`. These are lazy imports inside the methods, so there is no import cycle.
`io.py` uses `statistics.py`, and `statistics.py` uses `algorithms.py` (merge sort, quickselect, unique).

## Storage model
`Array([[1,2,3],[4,5,6]])` stores `data = [1,2,3,4,5,6]` and `shape = (2,3)`.
- The position of `(i0, …, i_{d−1})` is `Σ i_k s_k`, with strides `s = (12,4,1)` for shape `(2,3,4)`.
- `_flat_index` computes the position by Horner's rule (`result = result*size + index`), in O(d).
- `_FlatStorage(list)` raises `TypeError` on any length change (append, extend, insert, pop, remove, clear, del, `+=`, `*=` k≠1) and `ValueError` on a slice assignment of the wrong length.
- `shape`, `size` and `ndim` are read-only properties.
- Slicing returns a **copy** (a new Array), not a view.

## Element-wise engine
`_apply(left, right, rule)` works in four steps:
1. wrap scalars and lists as Arrays;
2. compute the broadcast shape: pad the shorter shape with 1s on the left, then each dimension must be equal or 1;
3. visit every output coordinate (`_coordinates`, a generator over row-major order);
4. map each output coordinate back to each operand, using index 0 on size-1 dimensions.

Cost: O(n·d) for n output cells.

## Data flow of the demo
```
CSV → load_csv ×3 (year, meter, kWh) → is_missing / finite / > 0 → describe, merge_sort, z_score
    → group_by(meter) → moving_average / moving_sum (fast vs naive) → yearly totals, variance ×2 → 4 charts
```

## Complexity summary
| Function | Time | Extra memory |
|---|---|---|
| element read `a[i,j]` | O(d) | O(1) |
| slicing k values | O(k·d) | O(k) (copy) |
| `_apply` (n cells) | O(n·d) | O(n) |
| `binary_search` | O(log n) (sorted input, no copy) | O(1) |
| `bubble_sort` / `merge_sort` / `quicksort` | O(n²) / O(n log n) / expected O(n log n) | O(n) |
| `quickselect`, `median_select` | expected O(n) | O(n) (copy) |
| `unique`, `duplicates`, `frequency`, `pair_sum`, `group_by` | expected O(n) | O(n) |
| `top_k` | O(n log k) | O(k) |
| `prefix_sum` / `range_sum` | O(n) / O(1) | O(n) / O(1) |
| `moving_sum`, `moving_average`, `sliding_window_max` | O(n) | O(n) |
| `*_naive` twins (unique, pair sum, moving sum, range sums) | O(n²), O(n²), O(n·w), O(n·q) | — |
| `variance` (Welford) | O(n) | O(1) beyond the input copy |
| `matmul` (any order) | O(m·k·n) | O(m·n) |
| `histogram_data` | O(n + k) | O(k) |
