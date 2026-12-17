# Demo dataset: what `boumerdes_consumption.csv` contains

4 of the 20 readings are present; 16 are blank and are handled as missing data.

| Item | Value |
|---|---|
| Cited source (as stated in the project's companion book) | Cour des comptes (Algeria), *Rapport annuel 2024*, printed p. 243 |
| Scope | annual electricity consumption (kWh) of five selected public-lighting meters in the commune of Ouled Aissa, wilaya of Boumerdès, 2019–2022 |
| Not | the consumption of the whole wilaya, nor a complete Sonelgaz dataset |
| Layout | 20 rows (5 meters × 4 years) + header: `year,meter,consumption_kwh,status` |

## Present values
The four values of meter EP ENTREE O/AISSA are derived from the book. No value was estimated, interpolated or read
off a chart.

## Where each present value comes from (`status` column)
| Rows | Status | Origin |
|---|---|---|
| 4 × `EP ENTREE O/AISSA` | `DERIVED_FROM_BOOK` | The book prints the 2019 reading (77 685 kWh, p. 5 and p. 33) and the window-2 moving sums of this meter, [147 071, 128 912, 109 029] (p. 33, p. 41). Successive subtraction gives 2020 = 69 386, 2021 = 59 526 and 2022 = 49 503. Their total, 256 100 kWh, equals the meter total the book prints, which is an independent check. |
| 16 others | `NOT_TRANSCRIBED` | consumption left blank. The meter names and their order come from the bar chart on p. 41 of the book. |

## Book numbers that need the complete file
The book prints the following results for the complete file: mean 30 050.35 kWh, median 24 275.5, total 601 007, yearly totals 199 410 / 159 636 / 132 651 / 109 310, histogram counts [8, 4, 3, 2, 1, 2] and a population variance of 412 081 136.73. `scripts/check_against_book.py` lists every such number as `NOT_COMPUTABLE` until the 16 values are added. With the full file, run:
```bash
python examples/demo.py --csv FULL.csv
python scripts/check_against_book.py --csv FULL.csv     # every DATA row should then read MATCH
```

## To complete the file
Transcribe the 16 readings from the cited report, set `status` to `REPORTED`, and keep the meter and year
order. Personal data: none (meter labels are public-lighting installations).
