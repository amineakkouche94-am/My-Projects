# Project history

## Original project (course *Programming*, Option A: NumPy forbidden)

`mininum` was written for the M1 programming course, option A: build a NumPy-like array library in pure Python,
without NumPy. The project is documented in the 44-page companion book *Mini NumPy, line by line*, which explains
the architecture and gives, for every function, a card with its line range, the first line of each block, what the
block does, why it exists and its cost. The book names all 73 test methods and prints the demo and benchmark results.

## 2026 edition (this repository)

The 2026 edition is rebuilt from the companion book, used as the specification:

1. same modules, function names, signatures, error types and algorithms as the function cards;
2. the 73 test methods named in the book (diffed name by name), with 268 assertions;
3. an automatic comparison with every number the book prints (`scripts/check_against_book.py`);
4. new for this edition: fault injection (`scripts/mutation_check.py`), wheel packaging check, CI on Python
   3.10–3.13, generated API reference and figures.

Behaviours the book reports for the original code and that this edition reproduces exactly:

- `variance_naive(10^12 + {1..5}) = −134 217 728` and `variance = 2.0` (book p. 24);
- 8 192 vs 4 352 `Array` index calls for `matmul` and `matmul_ikj` at n = 16 (p. 27);
- at most 11 reads for a binary search over 1 024 items (p. 36);
- the window-2 moving averages and sums of the selected meter (p. 41).

Where the book is silent, the choices are recorded as decisions DD-09 to DD-12 ([design decisions](design-decisions.md)).
Line counts and small API details that differ from the book are listed in [companion_update_notes.md](companion_update_notes.md).
