import math

from .array import Array
from .algorithms import merge_sort, quickselect, unique as unique_values


def _values(data):
    if isinstance(data, Array):
        return list(data.data)
    return list(data)


def _mean_scaled(values):
    scale = max(abs(value) for value in values)
    if scale == 0:
        return 0.0
    return (math.fsum(value / scale for value in values) / len(values)) * scale


# Note: sum, min and max below deliberately shadow Python's built-ins inside this module.

def sum(data):
    total = 0
    for value in _values(data):
        total += value
    return total


def min(data):
    values = _values(data)
    if not values:
        raise ValueError("min() of an empty sequence")
    smallest = values[0]
    for value in values[1:]:
        if value < smallest:
            smallest = value
    return smallest


def max(data):
    values = _values(data)
    if not values:
        raise ValueError("max() of an empty sequence")
    largest = values[0]
    for value in values[1:]:
        if value > largest:
            largest = value
    return largest


def mean(data):
    values = _values(data)
    if not values:
        raise ValueError("Cannot compute the mean of an empty sequence")
    total = sum(values)
    try:
        result = total / len(values)
    except OverflowError:
        return _mean_scaled(values)
    if isinstance(result, float) and not math.isfinite(result):
        return _mean_scaled(values)
    return result


def _midpoint(left, right):
    if (left < 0) != (right < 0):
        return (left + right) / 2          # opposite signs: the sum cannot overflow
    return left + (right - left) / 2       # same sign: the difference cannot overflow


def median(data):
    values = merge_sort(data).data
    if len(values) == 0:
        raise ValueError("Cannot compute the median of an empty sequence")
    middle = len(values) // 2
    if len(values) % 2 == 1:
        return values[middle]
    return _midpoint(values[middle - 1], values[middle])


def median_select(data):
    values = _values(data)
    if not values:
        raise ValueError("Cannot compute the median of an empty sequence")
    middle = len(values) // 2
    if len(values) % 2 == 1:
        return quickselect(values, middle)
    left = quickselect(values, middle - 1)
    right = quickselect(values, middle)
    return _midpoint(left, right)


def variance_naive(data):
    """Population variance as E[X^2] - E[X]^2. Kept on purpose: it is numerically unsafe."""
    values = _values(data)
    if not values:
        raise ValueError("Cannot compute the variance of an empty sequence")
    average = mean(values)
    average_square = sum([value * value for value in values]) / len(values)
    return average_square - average * average


def _welford(values, divisor):
    count = 0
    current_mean = 0
    total = 0
    for value in values:
        count += 1
        difference = value - current_mean
        current_mean += difference / count
        total += difference * (value - current_mean)
    try:
        if not math.isfinite(current_mean) or not math.isfinite(total):
            return None
    except OverflowError:
        return None
    result = total / divisor
    try:
        if not math.isfinite(result):
            return None
    except OverflowError:
        return None
    return result, math.sqrt(result if result > 0 else 0)


def _variance_results(values, sample):
    divisor = len(values) - 1 if sample else len(values)
    try:
        direct = _welford(values, divisor)
        if direct is not None:
            return direct
        scale = max([abs(value) for value in values])
        scaled = _welford([value / scale for value in values], divisor)
        if scaled is None:
            raise OverflowError("variance overflow")
        scaled_variance, scaled_deviation = scaled
        return scaled_variance * scale * scale, scaled_deviation * scale
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Variance needs finite numeric values") from error


def variance(data, sample=False):
    """Welford variance; population (divide by n) by default, sample (n - 1) with sample=True."""
    values = _values(data)
    if len(values) < (2 if sample else 1):
        raise ValueError("Sample variance needs at least 2 values" if sample else "Variance needs at least 1 value")
    return _variance_results(values, sample)[0]


def standard_deviation(data, sample=False):
    values = _values(data)
    if len(values) < (2 if sample else 1):
        raise ValueError("Sample standard deviation needs at least 2 values" if sample
                         else "Standard deviation needs at least 1 value")
    return _variance_results(values, sample)[1]


def argmin(data):
    values = _values(data)
    if not values:
        raise ValueError("argmin() of an empty sequence")
    best = 0
    for index in range(1, len(values)):
        if values[index] < values[best]:
            best = index
    return best


def argmax(data):
    values = _values(data)
    if not values:
        raise ValueError("argmax() of an empty sequence")
    best = 0
    for index in range(1, len(values)):
        if values[index] > values[best]:
            best = index
    return best


def count(data, target):
    total = 0
    for value in _values(data):
        if value == target:
            total += 1
    return total


def unique(data):
    return unique_values(data)


def describe(data):
    """Eight summary statistics in one dictionary (O(n log n) because of the median)."""
    values = _values(data)
    if not values:
        raise ValueError("Cannot describe an empty sequence")
    return {
        "count": len(values),
        "sum": sum(values),
        "mean": mean(values),
        "median": median(values),
        "variance": variance(values),
        "std": standard_deviation(values),
        "min": min(values),
        "max": max(values),
    }
