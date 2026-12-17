import math
import sys

from .array import Array


def _values(data):
    if isinstance(data, Array):
        if data.ndim != 1:
            raise ValueError("Plotting needs a 1-D array (a vector)")
        return list(data.data)
    return list(data)


def _numeric_values(values, name):
    numbers = []
    for value in values:
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise TypeError(f"{name} must contain only numbers, found {value!r}")
        try:
            number = float(value)
        except OverflowError as error:
            raise ValueError(f"{name} contains a number too large for a float") from error
        if not math.isfinite(number):
            raise ValueError(f"{name} must contain only finite numbers, found {value!r}")
        numbers.append(number)
    return numbers


def _clamp(value):
    if value > sys.float_info.max:
        return sys.float_info.max
    if value < -sys.float_info.max:
        return -sys.float_info.max
    return value


def axis_range(data, padding=0.05, include_zero=False):
    """(lower, upper) axis limits: [min - d, max + d] with d = padding * (max - min)."""
    values = _numeric_values(_values(data), "data")
    if not values:
        raise ValueError("axis_range() needs at least one value")
    if isinstance(padding, bool) or not isinstance(padding, (int, float)) or not 0 <= padding < 1:
        raise ValueError("padding must be a number in [0, 1)")
    low = min(values)
    high = max(values)
    if include_zero:
        low = min(low, 0.0)
        high = max(high, 0.0)
    if low == high:
        width = abs(low) * (padding if padding > 0 else 0.05)
        if width == 0:
            width = 0.5
        lower = _clamp(low - width)
        upper = _clamp(high + width)
        if include_zero and low == 0:
            lower = 0.0
    else:
        delta = padding * high - padding * low
        lower = _clamp(low - delta)
        upper = _clamp(high + delta)
        if include_zero and low == 0:
            lower = 0.0
        if include_zero and high == 0:
            upper = 0.0
    if lower == upper:
        lower = math.nextafter(lower, -math.inf)
        upper = math.nextafter(upper, math.inf)
        lower, upper = _clamp(lower), _clamp(upper)
    if not lower < upper:
        raise ValueError("Cannot build a non-empty axis range for these values")
    return (lower, upper)


def _pyplot():
    try:
        import matplotlib.pyplot as plt
    except ImportError as error:
        raise ImportError("Drawing needs Matplotlib: pip install matplotlib") from error
    return plt


def plot(data, show=True):
    values = _values(data)
    return line(list(range(len(values))), values, show=show)


def _xy(x, y):
    x_values = _numeric_values(_values(x), "x")
    y_values = _numeric_values(_values(y), "y")
    if len(x_values) != len(y_values):
        raise ValueError("x and y must have the same length")
    if not x_values:
        raise ValueError("Nothing to plot: x and y are empty")
    return x_values, y_values


def line(x, y, show=True):
    x_values, y_values = _xy(x, y)
    plt = _pyplot()
    figure, axis = plt.subplots()
    axis.plot(x_values, y_values)
    axis.set_xlabel("x")
    axis.set_ylabel("y")
    axis.set_xlim(*axis_range(x_values))
    axis.set_ylim(*axis_range(y_values))
    if show:
        plt.show()
    return figure, axis


def scatter(x, y, show=True):
    x_values, y_values = _xy(x, y)
    plt = _pyplot()
    figure, axis = plt.subplots()
    axis.scatter(x_values, y_values)
    axis.set_xlabel("x")
    axis.set_ylabel("y")
    axis.set_xlim(*axis_range(x_values))
    axis.set_ylim(*axis_range(y_values))
    if show:
        plt.show()
    return figure, axis


def bar(categories, frequencies, show=True):
    labels = _values(categories)
    frequency_values = _numeric_values(_values(frequencies), "frequencies")
    if len(labels) != len(frequency_values):
        raise ValueError("bar() needs one height per category")
    if not labels:
        raise ValueError("Nothing to plot: no categories")
    plt = _pyplot()
    figure, axis = plt.subplots()
    axis.bar([str(label) for label in labels], frequency_values)
    distinct = len(dict.fromkeys(str(label) for label in labels))
    axis.set_xlim(-0.5, distinct - 0.5)
    axis.set_ylim(*axis_range(frequency_values, include_zero=True))
    axis.set_xlabel("category")
    axis.set_ylabel("frequency")
    if show:
        plt.show()
    return figure, axis


def _interpolate(low, high, fraction, span):
    if fraction <= 0:
        return low
    if fraction >= 1:
        return high
    if math.isfinite(span):
        return low + fraction * span
    return low * (1 - fraction) + high * fraction


def _histogram_edges(low, high, bins):
    if low == high:
        width = abs(low) * 0.5 if low != 0 else 0.5
        left = _clamp(low - width)
        right = _clamp(high + width)
    else:
        left, right = low, high
    for _attempt in range(4 * bins + 64):
        span = right - left
        edges = [_interpolate(left, right, index / bins, span) for index in range(bins + 1)]
        if all(edges[index] < edges[index + 1] for index in range(bins)):
            break
        widened_left = _clamp(math.nextafter(left, -math.inf))
        widened_right = _clamp(math.nextafter(right, math.inf))
        if widened_left == left and widened_right == right:
            break
        left, right = widened_left, widened_right
    if any(not math.isfinite(edge) for edge in edges) or any(edges[i] >= edges[i + 1] for i in range(bins)):
        raise ValueError("Cannot build increasing histogram edges for these values")
    return edges


def histogram_data(data, bins=10):
    """Histogram counted by Mini NumPy: (centers, counts, edges) as three Arrays. O(n + bins)."""
    values = _numeric_values(_values(data), "data")
    if not values:
        raise ValueError("histogram_data() needs at least one value")
    if isinstance(bins, bool) or not isinstance(bins, int) or bins < 1:
        raise ValueError("bins must be a positive integer")
    low = min(values)
    high = max(values)
    edges = _histogram_edges(low, high, bins)
    frequencies = [0] * bins
    if low == high:
        index = 0
        while index < bins - 1 and not edges[index] <= low < edges[index + 1]:
            index += 1
        frequencies[index] = len(values)
    else:
        start, stop = edges[0], edges[-1]
        span = stop - start
        for value in values:
            if value == high:
                frequencies[bins - 1] += 1
                continue
            if value == low:
                frequencies[0] += 1
                continue
            if math.isfinite(span):
                position = (value - start) / span * bins
            else:
                position = (value / 2 - start / 2) / (stop / 2 - start / 2) * bins
            nearest = round(position)
            if abs(position - nearest) <= 8 * math.ulp(float(max(1, nearest))):
                position = nearest
            index = max(0, min(bins - 1, math.floor(position)))
            frequencies[index] += 1
    centers = [edges[index] / 2 + edges[index + 1] / 2 for index in range(bins)]
    return Array(centers), Array(frequencies), Array(edges)


def histogram(data, bins=10, show=True):
    centers, counts, edges = histogram_data(data, bins)
    edge_values = edges.data
    widths = []
    for index in range(bins):
        width = edge_values[index + 1] - edge_values[index]
        if not math.isfinite(width) or width <= 0:
            width = abs(centers.data[index]) * 0.1 or 1.0
        widths.append(width)
    plt = _pyplot()
    figure, axis = plt.subplots()
    axis.bar(list(centers.data), list(counts.data), width=widths, edgecolor="black", align="center")
    axis.set_xlabel("value")
    axis.set_ylabel("count")
    if edge_values[0] < edge_values[-1]:
        axis.set_xlim(edge_values[0], edge_values[-1])
    axis.set_ylim(0, max(counts.data) * 1.05 if max(counts.data) > 0 else 1)
    if show:
        plt.show()
    return figure, axis
