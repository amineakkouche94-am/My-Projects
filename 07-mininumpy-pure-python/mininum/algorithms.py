import random
from collections import deque

from .array import Array


def _values(data):
    if isinstance(data, Array):
        return list(data.data)
    return list(data)


# --- Searching -----------------------------------------------------------------------------

def linear_search(data, target):
    """Index of the first value equal to target, or -1. O(n)."""
    for index, value in enumerate(_values(data)):
        if value == target:
            return index
    return -1


def binary_search(data, target):
    """Index of target in ascending data, or -1. O(log n); the data must already be sorted."""
    values = data.data if isinstance(data, Array) else data
    if not hasattr(values, "__len__") or not hasattr(values, "__getitem__"):
        values = list(values)
    left = 0
    right = len(values) - 1
    while left <= right:
        middle = (left + right) // 2
        value = values[middle]
        if value == target:
            return middle
        if value < target:
            left = middle + 1
        else:
            right = middle - 1
    return -1


# --- Sorting -------------------------------------------------------------------------------

def bubble_sort(data):
    """Sorted copy by neighbour swaps. O(n^2), O(n) if already sorted. Stable."""
    values = _values(data)
    for end in range(len(values) - 1, 0, -1):
        changed = False
        for index in range(end):
            if values[index] > values[index + 1]:
                values[index], values[index + 1] = values[index + 1], values[index]
                changed = True
        if not changed:
            break
    return Array(values)


def merge_sort(data):
    """Sorted copy by divide and conquer. O(n log n) always. Stable."""
    values = _values(data)

    def sort(items):
        if len(items) <= 1:
            return items
        middle = len(items) // 2
        left = sort(items[:middle])
        right = sort(items[middle:])
        merged = []
        i = 0
        j = 0
        while i < len(left) and j < len(right):
            if left[i] <= right[j]:
                merged.append(left[i])
                i += 1
            else:
                merged.append(right[j])
                j += 1
        merged.extend(left[i:])
        merged.extend(right[j:])
        return merged

    return Array(sort(values))


def quicksort(data):
    """Sorted copy; random pivot, three-way partition, iterative. Expected O(n log n). Not stable."""
    values = _values(data)
    pending = [(0, len(values) - 1)]
    while pending:
        left, right = pending.pop()
        while left < right:
            pivot = values[random.randrange(left, right + 1)]
            lower = left
            current = left
            upper = right
            while current <= upper:
                if values[current] < pivot:
                    values[lower], values[current] = values[current], values[lower]
                    lower += 1
                    current += 1
                elif values[current] > pivot:
                    values[current], values[upper] = values[upper], values[current]
                    upper -= 1
                else:
                    current += 1
            left_size = lower - left
            right_size = right - upper
            if left_size < right_size:
                pending.append((upper + 1, right))
                right = lower - 1
            else:
                pending.append((left, lower - 1))
                left = upper + 1
    return Array(values)


# --- Selection -----------------------------------------------------------------------------

def quickselect(data, k):
    """Value at position k of the sorted data, without sorting. Expected O(n)."""
    values = _values(data)
    if not isinstance(k, int) or isinstance(k, bool):
        raise TypeError("k must be an integer")
    if k < 0:
        k += len(values)
    if k < 0 or k >= len(values):
        raise IndexError("k is out of range for this data")
    left = 0
    right = len(values) - 1
    while left <= right:
        pivot = values[random.randrange(left, right + 1)]
        lower = left
        current = left
        upper = right
        while current <= upper:
            if values[current] < pivot:
                values[lower], values[current] = values[current], values[lower]
                lower += 1
                current += 1
            elif values[current] > pivot:
                values[current], values[upper] = values[upper], values[current]
                upper -= 1
            else:
                current += 1
        if k < lower:
            right = lower - 1
        elif k > upper:
            left = upper + 1
        else:
            return pivot
    raise RuntimeError("Selection failed")


# --- Hashing -------------------------------------------------------------------------------

def unique(data):
    """Distinct values in first-seen order. Expected O(n) with a set."""
    seen = set()
    result = []
    for value in _values(data):
        if value not in seen:
            seen.add(value)
            result.append(value)
    return Array(result)


def duplicates(data):
    """Values that occur more than once, each reported once, in the order of their second occurrence."""
    seen = set()
    reported = set()
    result = []
    for value in _values(data):
        if value in seen:
            if value not in reported:
                reported.add(value)
                result.append(value)
        else:
            seen.add(value)
    return Array(result)


def frequency(data):
    """Dictionary value -> number of occurrences. Expected O(n)."""
    counts = {}
    for value in _values(data):
        counts[value] = counts.get(value, 0) + 1
    return counts


def contains(data, target):
    """Membership test through a set (O(n) to build, expected O(1) per look-up)."""
    return target in set(_values(data))


def group_by(data, key_function):
    """Dictionary key -> list of the values with that key, in input order."""
    groups = {}
    for value in _values(data):
        groups.setdefault(key_function(value), []).append(value)
    return groups


def pair_sum(data, target):
    """First pair (a, b) of values, a before b, with a + b == target, or None. Expected O(n)."""
    values = _values(data)
    seen = set()
    for value in values:
        needed = target - value
        if needed in seen:
            return (needed, value)
        seen.add(value)
    return None


def top_k(data, k):
    """The k largest values, largest first, using a hand-written min-heap of size k. O(n log k)."""
    values = _values(data)
    if not isinstance(k, int) or isinstance(k, bool) or k < 0 or k > len(values):
        raise ValueError("k must be an integer between 0 and the number of values")
    heap = []
    if k == 0:
        return Array([])

    def push(value):
        heap.append(value)
        index = len(heap) - 1
        while index > 0:
            parent = (index - 1) // 2
            if heap[index] >= heap[parent]:
                break
            heap[index], heap[parent] = heap[parent], heap[index]
            index = parent

    def pop():
        top = heap[0]
        last = heap.pop()
        if heap:
            heap[0] = last
            index = 0
            while True:
                left = 2 * index + 1
                right = left + 1
                smallest = index
                if left < len(heap) and heap[left] < heap[smallest]:
                    smallest = left
                if right < len(heap) and heap[right] < heap[smallest]:
                    smallest = right
                if smallest == index:
                    break
                heap[index], heap[smallest] = heap[smallest], heap[index]
                index = smallest
        return top

    for value in values:
        if len(heap) < k:
            push(value)
        elif value > heap[0]:
            pop()
            push(value)
    result = []
    while heap:
        result.append(pop())
    result.reverse()
    return Array(result)


# --- Prefix sums ---------------------------------------------------------------------------

def prefix_sum(data):
    """P with P[0] = 0 and P[i+1] = P[i] + A[i] (length n + 1). O(n)."""
    result = [0]
    for value in _values(data):
        result.append(result[-1] + value)
    return Array(result)


def range_sum(prefix, left, right):
    """Sum of A[left:right] (half-open range [left, right)) from a prefix array, in O(1).

    0 <= left <= right <= n, where n = len(prefix) - 1.
    """
    if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
        raise TypeError("Range boundaries must be integers")
    values = prefix.data if isinstance(prefix, Array) else prefix
    if not hasattr(values, "__len__") or not hasattr(values, "__getitem__"):
        values = list(values)
    if left < 0 or right < left or right >= len(values):
        raise IndexError("Range must satisfy 0 <= left <= right <= n")
    try:
        return values[right] - values[left]
    except TypeError as error:
        raise TypeError("The prefix array must contain numbers") from error


def cumulative_sum(data):
    """Running totals without the leading 0 (length n). O(n)."""
    result = []
    total = 0
    for value in _values(data):
        total += value
        result.append(total)
    return Array(result)


def difference_array(data):
    """First value, then each value minus the previous one (inverse of cumulative_sum). O(n)."""
    values = _values(data)
    if not values:
        return Array([])
    result = [values[0]]
    for index in range(1, len(values)):
        result.append(values[index] - values[index - 1])
    return Array(result)


# --- Sliding windows -----------------------------------------------------------------------

def _validate_window(window, length):
    if not isinstance(window, int) or isinstance(window, bool) or window < 1 or window > length:
        raise ValueError("window must be an integer between 1 and the number of values")


def moving_sum(data, window):
    """Sum of every window of `window` consecutive values; O(n) sliding update."""
    values = _values(data)
    _validate_window(window, len(values))
    current = 0
    for index in range(window):
        current += values[index]
    result = [current]
    for index in range(window, len(values)):
        current += values[index] - values[index - window]
        result.append(current)
    return Array(result)


def moving_sum_naive(data, window):
    """Same result as moving_sum, re-adding every window: O(n w)."""
    values = _values(data)
    _validate_window(window, len(values))
    result = []
    for start in range(len(values) - window + 1):
        total = 0
        for index in range(start, start + window):
            total += values[index]
        result.append(total)
    return Array(result)


def moving_average(data, window):
    """Mean of every window through a prefix array: O(n)."""
    values = _values(data)
    _validate_window(window, len(values))
    prefix = [0]
    for value in values:
        prefix.append(prefix[-1] + value)
    result = []
    for end in range(window, len(values) + 1):
        result.append((prefix[end] - prefix[end - window]) / window)
    return Array(result)


def moving_average_naive(data, window):
    """Mean of every window by direct summation: O(n w)."""
    values = _values(data)
    _validate_window(window, len(values))
    result = []
    for start in range(len(values) - window + 1):
        total = 0
        for index in range(start, start + window):
            total += values[index]
        result.append(total / window)
    return Array(result)


def sliding_window_max(data, window):
    """Maximum of every window with a monotonic deque of positions: O(n)."""
    values = _values(data)
    _validate_window(window, len(values))
    indexes = deque()
    result = []
    for index, value in enumerate(values):
        while indexes and indexes[0] <= index - window:
            indexes.popleft()
        while indexes and values[indexes[-1]] <= value:
            indexes.pop()
        indexes.append(index)
        if index >= window - 1:
            result.append(values[indexes[0]])
    return Array(result)


# --- Naive twins and batch queries ---------------------------------------------------------

def unique_naive(data):
    """Same result as unique, comparing with every kept value: O(n^2)."""
    result = []
    for value in _values(data):
        found = False
        for kept in result:
            if kept == value:
                found = True
                break
        if not found:
            result.append(value)
    return Array(result)


def unique_sorted(data):
    """Distinct values in ascending order, sort-based: O(n log n). Works for unhashable-but-orderable values."""
    result = []
    for value in merge_sort(data).data:
        if not result or value != result[-1]:
            result.append(value)
    return Array(result)


def pair_sum_naive(data, target):
    """Same contract as pair_sum, trying every pair i < j: O(n^2)."""
    values = _values(data)
    for j in range(len(values)):
        for i in range(j):
            if values[i] + values[j] == target:
                return (values[i], values[j])
    return None


def range_sums_naive(data, queries):
    """Sum of data[left:right] for each (left, right) query by direct addition: O(n q)."""
    values = _values(data)
    result = []
    for left, right in queries:
        if not isinstance(left, int) or isinstance(left, bool) or not isinstance(right, int) or isinstance(right, bool):
            raise TypeError("Range boundaries must be integers")
        if left < 0 or right < left or right > len(values):
            raise IndexError("Range must satisfy 0 <= left <= right <= n")
        total = 0
        for index in range(left, right):
            total += values[index]
        result.append(total)
    return Array(result)


def range_sums(data, queries):
    """Same result as range_sums_naive with one prefix array: O(n + q)."""
    prefix = prefix_sum(data)
    return Array([range_sum(prefix, left, right) for left, right in queries])
