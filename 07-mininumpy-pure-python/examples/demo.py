"""Integrated application: public-lighting meter readings, Ouled Aissa (Boumerdes), 2019-2022.

Pipeline (as described in the companion book): load -> detect missing -> remove invalid -> filter
-> describe -> group by meter / year -> compare naive and optimised twins -> draw four charts.

Data status in this repository: the original 20-value CSV was not available. The bundled CSV keeps the
20-row layout; the four readings of meter EP ENTREE O/AISSA are derived from values printed in the
book, and the other 16 readings are left blank (missing) until they are transcribed from the cited
report. The pipeline treats them exactly like missing values in a dirty file. See examples/DATA.md.

Usage: python examples/demo.py [--csv PATH] [--save DIR] [--show]
"""
import argparse
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from mininum import Array  # noqa: E402
from mininum.algorithms import (group_by, merge_sort, moving_average, moving_average_naive,  # noqa: E402
                                moving_sum, moving_sum_naive, unique)
from mininum.io import filter_values, is_missing, load_csv, z_score  # noqa: E402
from mininum.plot import bar, histogram, histogram_data, line, scatter  # noqa: E402
from mininum.statistics import describe, mean, variance, variance_naive  # noqa: E402

SELECTED_METER = "EP ENTREE O/AISSA"
EXPECTED_METERS = 5


def compute(file_path):
    """Run the analysis and return every printed number in a dictionary (used by the checker)."""
    years = load_csv(file_path, column="year").data
    meters = load_csv(file_path, column="meter").data
    raw_consumption = load_csv(file_path, column="consumption_kwh").data
    raw_records = list(zip(meters, years, raw_consumption))
    missing_count = sum(is_missing(value) for value in raw_consumption)
    without_missing_records = [record for record in raw_records if not is_missing(record[2])]
    valid_records = [
        record for record in without_missing_records
        if isinstance(record[2], (int, float)) and not isinstance(record[2], bool) and math.isfinite(record[2])
    ]
    consumption = Array([record[2] for record in valid_records])
    filtered_consumption = filter_values(consumption, lambda value: value > 0)
    clean_records = [record for record in valid_records if record[2] > 0]
    result = {
        "records": len(raw_records), "missing": missing_count,
        "without_missing": len(without_missing_records), "valid": len(valid_records),
        "positive": filtered_consumption.size,
        "meters_listed": unique(meters).to_list(),
        "meters_with_data": unique([record[0] for record in clean_records]).to_list(),
        "clean_records": clean_records,
    }
    values = filtered_consumption
    if values.size:
        summary = describe(values)
        result["describe"] = summary
        result["sorted_kwh"] = merge_sort(values).to_list()
        scores = z_score(values).data
        result["z_scores"] = list(zip(clean_records, scores))
        result["unusual"] = [(record, score) for record, score in zip(clean_records, scores) if abs(score) > 2]
        result["variance_welford"] = variance(values)
        result["variance_naive"] = variance_naive(values)
        result["histogram"] = histogram_data(values, bins=min(6, values.size))
    meter_groups = group_by(clean_records, lambda record: record[0])
    result["meter_totals"] = {meter: sum(record[2] for record in rows) for meter, rows in meter_groups.items()}
    selected_rows = sorted(meter_groups.get(SELECTED_METER, []), key=lambda row: row[1])
    selected_values = [row[2] for row in selected_rows]
    result["selected_years"] = [row[1] for row in selected_rows]
    result["selected_values"] = selected_values
    window = 2
    if len(selected_values) >= window:
        fast_average = moving_average(selected_values, window).data
        slow_average = moving_average_naive(selected_values, window).data
        fast_sums = moving_sum(selected_values, window).data
        slow_sums = moving_sum_naive(selected_values, window).data
        result["moving_average"] = (list(fast_average), list(slow_average),
                                    all(abs(a - b) < 1e-9 for a, b in zip(fast_average, slow_average)))
        result["moving_sum"] = (list(fast_sums), list(slow_sums), list(fast_sums) == list(slow_sums))
    unique_years = sorted(set(record[1] for record in clean_records))
    result["yearly_totals"] = {year: sum(record[2] for record in clean_records if record[1] == year)
                               for year in unique_years}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--csv", type=Path, default=Path(__file__).with_name("boumerdes_consumption.csv"))
    parser.add_argument("--save", type=Path, default=Path(__file__).with_name("output"))
    parser.add_argument("--show", action="store_true", help="open the four chart windows")
    options = parser.parse_args()
    r = compute(options.csv)

    print("DATA SOURCE: Cour des comptes (Algeria), Rapport annuel 2024, printed p. 243, as cited by the project;")
    print("five selected public-lighting meters in Ouled Aissa (Boumerdes), annual readings 2019-2022, kWh.")
    print("Not the consumption of the whole wilaya. See examples/DATA.md for what this file contains.")
    print()
    print("Number of records:", r["records"])
    print("Missing consumption values:", r["missing"])
    print("Records without missing values:", r["without_missing"])
    print("Valid finite numbers:", r["valid"])
    print("Positive readings kept:", r["positive"])
    print(f"Meters listed: {len(r['meters_listed'])}; meters with at least one reading: "
          f"{len(r['meters_with_data'])} {r['meters_with_data']}")
    if "describe" not in r:
        print("No usable readings: nothing to analyse.")
        return 0
    print()
    print("Descriptive statistics:", {key: (round(value, 4) if isinstance(value, float) else value)
                                      for key, value in r["describe"].items()})
    print("Sorted readings (merge_sort):", r["sorted_kwh"])
    if r["describe"]["count"] >= 3:
        print("Unusual readings (|z| > 2):", [(rec[0], rec[1], rec[2], round(z, 2)) for rec, z in r["unusual"]] or "none")
    else:
        print("z-scores not interpreted: fewer than 3 readings")
    print()
    print("Total consumption by selected meter:", r["meter_totals"])
    print("Selected meter:", SELECTED_METER, "years", r["selected_years"], "readings", r["selected_values"])
    if "moving_average" in r:
        fast, slow, same = r["moving_average"]
        print("Moving average, window 2, prefix sums:", fast)
        print("Moving average, window 2, direct     :", slow, "| same result:", same)
        fast, slow, same = r["moving_sum"]
        print("Moving sum, window 2, sliding:", fast, "| naive:", slow, "| same result:", same)
    print()
    coverage = f"{len(r['meters_with_data'])} of {EXPECTED_METERS} meters"
    print(f"Total recorded consumption per year ({coverage}):", r["yearly_totals"])
    print("Population variance, Welford       :", repr(r["variance_welford"]))
    print("Population variance, E[x^2]-E[x]^2 :", repr(r["variance_naive"]))
    print()
    print("THEORETICAL COMPLEXITIES")
    print("  load_csv, cleaning, z_score, describe without median: O(n)")
    print("  merge_sort and median: O(n log n) time, O(n) memory")
    print("  group_by and unique (hash tables): expected O(n)")
    print("  moving_sum / moving_average: O(n) versus naive O(n w)")
    print("  Welford variance: O(n) time, O(1) extra memory")
    print("  histogram_data: O(n + k) for k bins")

    import matplotlib
    if not options.show:
        matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    options.save.mkdir(parents=True, exist_ok=True)
    years = list(r["yearly_totals"])
    line_figure, line_axis = line(years, list(r["yearly_totals"].values()), show=False)
    line_axis.set_title(f"Annual total, meters with data ({coverage})")
    line_axis.set_xticks(years)
    line_axis.set_xlabel("Year")
    line_axis.set_ylabel("Recorded energy (kWh)")
    line_figure.tight_layout()
    clean = r["clean_records"]
    scatter_figure, scatter_axis = scatter([rec[1] for rec in clean], [rec[2] for rec in clean], show=False)
    scatter_axis.set_title("Reported consumption by meter and year")
    scatter_axis.set_xlabel("Year")
    scatter_axis.set_ylabel("Recorded energy (kWh)")
    scatter_figure.tight_layout()
    bar_figure, bar_axis = bar(list(r["meter_totals"]), list(r["meter_totals"].values()), show=False)
    bar_axis.set_title("Total recorded energy by selected meter")
    bar_axis.set_xlabel("Public-lighting meter")
    bar_axis.set_ylabel("Energy over 2019-2022 (kWh)")
    bar_figure.tight_layout()
    bins = min(6, len(clean))
    histogram_figure, histogram_axis = histogram([rec[2] for rec in clean], bins=bins, show=False)
    histogram_axis.set_title(f"Distribution of {len(clean)} reported readings ({bins} bins)")
    histogram_axis.set_xlabel("Recorded energy (kWh)")
    histogram_axis.set_ylabel("Number of observations")
    histogram_figure.tight_layout()
    for name, figure in (("line", line_figure), ("scatter", scatter_figure), ("bar", bar_figure),
                         ("histogram", histogram_figure)):
        figure.savefig(options.save / f"demo_{name}.png", dpi=120)
    print()
    print("Charts saved:", ", ".join(f"demo_{n}.png" for n in ("line", "scatter", "bar", "histogram")),
          "in", options.save.name + "/")
    if options.show:
        plt.show()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
