# Design limits and next steps — mininumpy-pure-python

1. **Demo dataset.** `examples/boumerdes_consumption.csv` holds the four readings of meter EP ENTREE O/AISSA and 16
   blank values (`examples/DATA.md`). The pipeline treats blanks as missing data. With the 16 readings added from
   the cited report, `scripts/check_against_book.py --csv FULL.csv` checks the book's demo statistics as well.
2. **Educational, not a NumPy replacement.** Every value is a Python object in a Python list; element access is a
   method call. Python's built-in `sorted` (written in C) is about 12× faster than `merge_sort` at n = 10⁶ on this machine (0.24 s vs 3.03 s).
3. **Copies, not views.** Slicing and reshaping copy the data (O(k) memory). Views are the next improvement.
4. **Broadcasting.** Right-aligned shapes, sizes equal or 1; no new-axis indexing, fancy or Boolean indexing.
5. **Matrix-product variants** have the same O(n³) arithmetic. `matmul_ikj` is faster only because it makes about half as
   many `Array.__getitem__` calls (n² + n³ vs 2n³). `matmul_blocked` brings no cache benefit in pure Python and is not
   faster than `ikj` here (`results/benchmark*/`).
6. **Hash-based functions** are O(1) per look-up on average; values must be hashable.
7. **Benchmark timings** come from one machine (see the console header) and change between machines; ratios and
   slopes are compared with the book.
8. **Numerical range.** Variance of values near ±10³⁰⁸ overflows to ∞ (documented in a test); mean, median and
   standard deviation stay finite through rescaling.
9. **Next improvements:** views instead of copies, compact numeric storage (the `array` module), more broadcasting rules.
