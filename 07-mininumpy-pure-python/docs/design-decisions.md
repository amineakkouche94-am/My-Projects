# Design decisions — mininumpy-pure-python

Decisions DD-01..08 are the eight decisions the companion book (chapter 2) explains; DD-09..12 were made in this rebuild.

| ID | Decision | Alternative rejected | Reason |
|---|---|---|---|
| DD-01 | Layers; imports point down | one big module | Each layer can be tested on its own; a change at the top cannot break the bottom |
| DD-02 | One flat list + shape | nested lists | One storage for any dimension; O(d) address formula; reshape keeps order |
| DD-03 | One engine (`_apply`) for 11 operations | a loop per operation | Broadcasting and shape checks written and tested once |
| DD-04 | Lazy imports (operators, `from_csv`, Matplotlib) | top-level imports | Breaks the `array` ↔ `operations` cycle; Mini NumPy works without Matplotlib |
| DD-05 | Copy on input (`_values`) | sorting the caller's list | No hidden side effects (tests check the input is unchanged) |
| DD-06 | Naive and optimised twins | only the fast version | The slow version is the trusted reference; tests compare them on random data; the benchmark measures the gain |
| DD-07 | Check early, fail loudly (`ValueError` / `TypeError` / `IndexError`) | let bad values travel | A wrong number that looks right is worse than an error |
| DD-08 | `_FlatStorage` + read-only properties | a plain list | The invariant `len(data) == prod(shape)` cannot be broken |
| DD-09 | `_midpoint` uses `(a+b)/2` when the signs differ and `a + (b−a)/2` otherwise | always `a + (b−a)/2` | With ±10³⁰⁸ the difference overflows; this rebuild's own test caught it (book test "±10³⁰⁸: median stays finite") |
| DD-10 | Histogram bin rule snaps a position within 8 ulp of an integer | plain `floor` | `0.7 − 0.4 = 0.29999999999999993` must land in bin 3 of [0, 1] with 10 bins |
| DD-11 | Demo split into `compute()` + `main()` | a flat script | The printed numbers become checkable against the book (`scripts/check_against_book.py`) |
| DD-12 | Partial dataset with blank values rather than estimates | estimating the 16 missing readings | Fabricated data would make every downstream statistic look real; blank cells exercise the cleaning pipeline |
