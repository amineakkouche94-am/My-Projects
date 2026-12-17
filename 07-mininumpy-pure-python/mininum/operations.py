from numbers import Number

from .array import Array, _coordinates, _flat_index


def _as_array(value):
    if isinstance(value, Array):
        return value
    if isinstance(value, Number):
        return Array(value)
    return Array(value)


def _broadcast_shape(shape_a, shape_b):
    result = []
    length = max(len(shape_a), len(shape_b))
    a = (1,) * (length - len(shape_a)) + shape_a
    b = (1,) * (length - len(shape_b)) + shape_b
    for size_a, size_b in zip(a, b):
        if size_a == size_b:
            result.append(size_a)
        elif size_a == 1:
            result.append(size_b)
        elif size_b == 1:
            result.append(size_a)
        else:
            raise ValueError(f"The array shapes {shape_a} and {shape_b} cannot be broadcast together")
    return tuple(result)


def _broadcast_value(array, output_coordinates, output_shape):
    missing = len(output_shape) - array.ndim
    source_coordinates = []
    for dimension, size in enumerate(array.shape):
        coordinate = output_coordinates[missing + dimension]
        source_coordinates.append(0 if size == 1 else coordinate)
    return array.data[_flat_index(source_coordinates, array.shape)]


def _apply(left, right, function):
    a = _as_array(left)
    b = _as_array(right)
    shape = _broadcast_shape(a.shape, b.shape)
    result = []
    for coordinates in _coordinates(shape):
        value_a = _broadcast_value(a, coordinates, shape)
        value_b = _broadcast_value(b, coordinates, shape)
        result.append(function(value_a, value_b))
    return Array(result, shape)


def add(left, right):
    return _apply(left, right, lambda a, b: a + b)


def subtract(left, right):
    return _apply(left, right, lambda a, b: a - b)


def multiply(left, right):
    return _apply(left, right, lambda a, b: a * b)


def divide(left, right):
    def calculate(a, b):
        if b == 0:
            raise ZeroDivisionError("Division by zero in an element-wise divide")
        return a / b
    return _apply(left, right, calculate)


def equal(left, right):
    return _apply(left, right, lambda a, b: a == b)


def not_equal(left, right):
    return _apply(left, right, lambda a, b: a != b)


def less(left, right):
    return _apply(left, right, lambda a, b: a < b)


def less_equal(left, right):
    return _apply(left, right, lambda a, b: a <= b)


def greater(left, right):
    return _apply(left, right, lambda a, b: a > b)


def greater_equal(left, right):
    return _apply(left, right, lambda a, b: a >= b)


def absolute(array):
    return _apply(array, 0, lambda a, _unused: abs(a))
