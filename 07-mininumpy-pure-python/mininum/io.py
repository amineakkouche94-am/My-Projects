import csv
import math

from .array import Array
from .statistics import mean, median, standard_deviation


def _parse_value(value):
    if value is None:
        return None
    text = value.strip()
    if text == "":
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text


def _read_rows(reader, expected_width=None):
    rows = []
    width = expected_width
    for line_number, row in enumerate(reader, start=2 if expected_width is not None else 1):
        if not row:
            continue
        if width is None:
            width = len(row)
        if len(row) > width:
            raise ValueError(f"Line {line_number}: {len(row)} fields, expected at most {width}")
        parsed = [_parse_value(value) for value in row]
        parsed.extend([None] * (width - len(parsed)))
        rows.append(parsed)
    return rows


def load_csv(path, column=None, delimiter=",", has_header=True):
    """Read a CSV file into an Array: one column (1-D) or the whole table (2-D).

    Blank fields become None (missing). Numbers are parsed as int, then float; other text is kept.
    """
    with open(path, newline="", encoding="utf-8-sig") as file:
        reader = csv.reader(file, delimiter=delimiter)
        if has_header:
            header = next(reader, None)
            if header is None:
                return Array([])
            headers = [name.strip() for name in header]
            if any(name == "" for name in headers):
                raise ValueError("Header contains an empty column name")
            if len(set(headers)) != len(headers):
                raise ValueError("Header contains duplicate column names")
            rows = _read_rows(reader, len(headers))
            if column is not None:
                if isinstance(column, int) and not isinstance(column, bool):
                    if column < 0 or column >= len(headers):
                        raise IndexError(f"Column {column} does not exist")
                    column_index = column
                else:
                    if column not in headers:
                        raise KeyError(f"Column {column!r} not found in header {headers}")
                    column_index = headers.index(column)
                return Array([row[column_index] for row in rows])
        else:
            rows = _read_rows(reader)
            if column is not None:
                if not isinstance(column, int) or isinstance(column, bool):
                    raise TypeError("Without a header, column must be an integer position")
                if rows and (column < 0 or column >= len(rows[0])):
                    raise IndexError(f"Column {column} does not exist")
                return Array([row[column] for row in rows])
    if not rows:
        return Array([])
    return Array(rows)


def save_csv(data, path, header=None, delimiter=","):
    """Write an Array or a list to CSV; a 1-D sequence becomes one value per row."""
    rows = data.to_list() if isinstance(data, Array) else list(data)
    rows = [row if isinstance(row, (list, tuple)) else [row] for row in rows]
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, delimiter=delimiter)
        if header is not None:
            writer.writerow(header)
        writer.writerows(["" if value is None else value for value in row] for row in rows)


def is_missing(value):
    """Missing = nothing recorded: None, or text that is empty after removing spaces."""
    return value is None or (isinstance(value, str) and value.strip() == "")


def _values(data):
    if isinstance(data, Array):
        return list(data.data)
    return list(data)


def _valid_number(value):
    """Valid = an int or float (not bool) that is finite."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return False
    try:
        return math.isfinite(value)
    except OverflowError:
        return False


def drop_missing(data):
    return Array([value for value in _values(data) if not is_missing(value)])


def fill_missing(data, replacement="mean"):
    """Replace missing values by the mean, the median, or a constant."""
    values = _values(data)
    if not any(is_missing(value) for value in values):
        return Array(values)
    present = [value for value in values if not is_missing(value)]
    if not present:
        raise ValueError("Cannot fill: every value is missing")
    if replacement == "mean" or replacement == "median":
        if not all(_valid_number(value) for value in present):
            raise ValueError(f"Cannot fill with the {replacement}: present values must be finite numbers")
        fill = mean(present) if replacement == "mean" else median(present)
    else:
        fill = replacement
    return Array([fill if is_missing(value) else value for value in values])


def remove_invalid_numbers(data):
    return Array([value for value in _values(data) if _valid_number(value)])


def filter_values(data, predicate):
    return Array([value for value in _values(data) if predicate(value)])


def map_values(data, function):
    return Array([function(value) for value in _values(data)])


def normalize(data):
    """Min-max scaling to [0, 1]; constant data gives zeros."""
    values = _values(data)
    if not values:
        return Array([])
    if not all(_valid_number(value) for value in values):
        raise ValueError("normalize() needs finite numbers")
    low = min(values)
    high = max(values)
    if low == high:
        return Array([0.0] * len(values))
    span = high - low
    try:
        if math.isfinite(span):
            return Array([(value - low) / span for value in values])
    except OverflowError:
        pass
    scale = max(abs(low), abs(high))
    scaled_low = low / scale
    scaled_span = high / scale - scaled_low
    return Array([(value / scale - scaled_low) / scaled_span for value in values])


def z_score(data):
    """Standard score (x - mean) / population standard deviation; constant data gives zeros."""
    values = _values(data)
    if not values:
        return Array([])
    if not all(_valid_number(value) for value in values):
        raise ValueError("z_score() needs finite numbers")
    average = mean(values)
    deviation = standard_deviation(values)
    if deviation == 0:
        return Array([0.0] * len(values))
    return Array([(value - average) / deviation for value in values])
