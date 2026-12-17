# Demo numbers versus the companion book (boumerdes_consumption.csv)

Valid readings in the file: 4 of 20.

LIBRARY rows reproduce measurements the book reports for the original code; DATA rows for the selected meter are consistency checks of values derived from the book (not independent).

| Kind | Quantity | Book | This run | Status |
|---|---|---|---|---|
| BOOK_CONSISTENCY | sum of yearly totals = total | `601007` | `601007` | MATCH |
| BOOK_CONSISTENCY | total / records = mean | `30050.35` | `30050.35` | MATCH |
| BOOK_CONSISTENCY | sqrt(Welford variance) = std | `20299.78` | `20299.78` | MATCH |
| BOOK_CONSISTENCY | z of the flagged reading | `2.35` | `2.35` | MATCH |
| BOOK_CONSISTENCY | moving sums + 2019 reading give the meter total | `256100` | `256100` | MATCH |
| BOOK_CONSISTENCY | moving averages = moving sums / 2 | `[73535.5, 64456.0, 54514.5]` | `[73535.5, 64456.0, 54514.5]` | MATCH |
| BOOK_CONSISTENCY | histogram counts sum to the records | `20` | `20` | MATCH |
| LIBRARY | variance_naive(1e12 + {1..5}) (book p. 24) | `-134217728.0` | `-134217728.0` | MATCH |
| LIBRARY | variance(1e12 + {1..5}) (book p. 24) | `2.0` | `2.0` | MATCH |
| LIBRARY | Array index calls in matmul, n = 16 (book p. 27) | `8192` | `8192` | MATCH |
| LIBRARY | Array index calls in matmul_ikj, n = 16 (book p. 27) | `4352` | `4352` | MATCH |
| DATA | selected meter readings 2019-2022 (derived) | `[77685, 69386, 59526, 49503]` | `[77685, 69386, 59526, 49503]` | MATCH |
| DATA | selected meter total | `256100` | `256100` | MATCH |
| DATA | moving average, window 2 | `[73535.5, 64456.0, 54514.5]` | `[73535.5, 64456.0, 54514.5]` | MATCH |
| DATA | moving sum, window 2 | `[147071, 128912, 109029]` | `[147071, 128912, 109029]` | MATCH |
| DATA | meter order | `['EP OULED AISSA', 'VIL OULED BOUSSADA', 'E-P CHALETS O AISSA', 'EP ENTREE O/AISSA', 'EP OULED LARBAA']` | `['EP OULED AISSA', 'VIL OULED BOUSSADA', 'E-P CHALETS O AISSA', 'EP ENTREE O/AISSA', 'EP OULED LARBAA']` | MATCH |
| DATA | records in the file | `20` | `20` | MATCH |
| DATA | missing values | `0` | `None` | NOT_COMPUTABLE |
| DATA | total kWh | `601007` | `None` | NOT_COMPUTABLE |
| DATA | mean kWh | `30050.35` | `None` | NOT_COMPUTABLE |
| DATA | median kWh | `24275.5` | `None` | NOT_COMPUTABLE |
| DATA | std kWh | `20299.78` | `None` | NOT_COMPUTABLE |
| DATA | Welford variance (repr) | `412081136.7274999` | `None` | NOT_COMPUTABLE |
| DATA | naive variance (repr) | `412081136.72749996` | `None` | NOT_COMPUTABLE |
| DATA | yearly totals | `{2019: 199410, 2020: 159636, 2021: 132651, 2022: 109310}` | `None` | NOT_COMPUTABLE |
| DATA | histogram counts, 6 bins | `[8, 4, 3, 2, 1, 2]` | `None` | NOT_COMPUTABLE |
| DATA | largest meter | `EP ENTREE O/AISSA` | `None` | NOT_COMPUTABLE |

Summary: 17 match, 0 mismatch, 10 not computable.
