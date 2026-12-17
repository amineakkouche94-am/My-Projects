from itertools import product
from math import prod


def _flatten_nested(data):
    if not isinstance(data, (list, tuple)):
        return [data], ()
    if len(data) == 0:
        return [], (0,)
    flat = []
    child_shape = None
    for item in data:
        values, shape = _flatten_nested(item)
        if child_shape is None:
            child_shape = shape
        elif child_shape != shape:
            raise ValueError("Nested lists must be rectangular (all rows the same shape)")
        flat.extend(values)
    return flat, (len(data),) + child_shape


def _coordinates(shape):
    if len(shape) == 0:
        yield ()
    else:
        yield from product(*(range(size) for size in shape))


def _flat_index(indices, shape):
    result = 0
    for index, size in zip(indices, shape):
        result = result * size + index
    return result


class _FlatStorage(list):
    """A list whose length can never change, so that len(data) == prod(shape) always holds.

    Operations that would change the length raise TypeError; a slice assignment with the wrong
    number of values raises ValueError. Replacing a value in place (data[i] = v) is allowed.
    """

    def append(self, value):
        raise TypeError("Array storage has a fixed length: append is not allowed")

    def extend(self, values):
        raise TypeError("Array storage has a fixed length: extend is not allowed")

    def insert(self, index, value):
        raise TypeError("Array storage has a fixed length: insert is not allowed")

    def pop(self, index=-1):
        raise TypeError("Array storage has a fixed length: pop is not allowed")

    def remove(self, value):
        raise TypeError("Array storage has a fixed length: remove is not allowed")

    def clear(self):
        raise TypeError("Array storage has a fixed length: clear is not allowed")

    def __delitem__(self, index):
        raise TypeError("Array storage has a fixed length: del is not allowed")

    def __iadd__(self, values):
        raise TypeError("Array storage has a fixed length: += is not allowed")

    def __imul__(self, count):
        if count != 1:
            raise TypeError("Array storage has a fixed length: *= is only allowed with 1")
        return self

    def __setitem__(self, index, value):
        if isinstance(index, slice):
            replacement = list(value)
            expected = len(range(*index.indices(len(self))))
            if len(replacement) != expected:
                raise ValueError("Slice assignment must keep the storage length unchanged")
            super().__setitem__(index, replacement)
        else:
            super().__setitem__(index, value)


class Array:
    def __init__(self, data, shape=None):
        if isinstance(data, Array):
            flat = data.data.copy()
            inferred = data.shape
        else:
            flat, inferred = _flatten_nested(data)
        if shape is None:
            shape = inferred
        elif isinstance(shape, int):
            if isinstance(shape, bool):
                raise ValueError("Shape dimensions must be non-negative integers")
            shape = (shape,)
        else:
            shape = tuple(shape)
        if any(not isinstance(size, int) or isinstance(size, bool) or size < 0 for size in shape):
            raise ValueError("Shape dimensions must be non-negative integers")
        if prod(shape) != len(flat):
            raise ValueError("Shape does not match the number of values")
        self._data = _FlatStorage(flat)
        self._shape = shape

    @property
    def data(self):
        return self._data

    @property
    def shape(self):
        return self._shape

    @property
    def size(self):
        return len(self._data)

    @property
    def ndim(self):
        return len(self._shape)

    @property
    def strides(self):
        result = [1] * self.ndim
        stride = 1
        for index in range(self.ndim - 1, -1, -1):
            result[index] = stride
            stride *= self.shape[index]
        return tuple(result)

    def reshape(self, *new_shape):
        if len(new_shape) == 1 and isinstance(new_shape[0], (tuple, list)):
            new_shape = tuple(new_shape[0])
        else:
            new_shape = tuple(new_shape)
        if new_shape.count(-1) > 1:
            raise ValueError("Only one dimension can be -1")
        if -1 in new_shape:
            known = prod(size for size in new_shape if size != -1)
            if known == 0 or self.size % known != 0:
                raise ValueError("Cannot infer the -1 dimension for this size")
            new_shape = tuple(self.size // known if size == -1 else size for size in new_shape)
        return Array(self.data.copy(), new_shape)

    def flatten(self):
        return Array(self.data.copy(), (self.size,))

    def copy(self):
        return Array(self.data.copy(), self.shape)

    @classmethod
    def from_csv(cls, path, column=None, delimiter=",", has_header=True):
        from .io import load_csv
        return cls(load_csv(path, column=column, delimiter=delimiter, has_header=has_header))

    def mean(self, axis=None):
        if axis is None:
            if self.size == 0:
                raise ValueError("Cannot compute the mean of an empty array")
            return sum(self.data) / self.size
        if not isinstance(axis, int) or isinstance(axis, bool):
            raise TypeError("axis must be an integer or None")
        if self.ndim == 0:
            raise ValueError("A scalar array has no axis")
        if axis < 0:
            axis += self.ndim
        if axis < 0 or axis >= self.ndim:
            raise ValueError("axis is out of range for this array")
        axis_size = self.shape[axis]
        if axis_size == 0:
            raise ValueError("Cannot compute the mean along an empty axis")
        output_shape = self.shape[:axis] + self.shape[axis + 1:]
        result = []
        for output_coordinates in _coordinates(output_shape):
            total = 0
            for index in range(axis_size):
                coordinates = output_coordinates[:axis] + (index,) + output_coordinates[axis:]
                total += self.data[_flat_index(coordinates, self.shape)]
            result.append(total / axis_size)
        if not output_shape:
            return result[0]
        return Array(result, output_shape)

    def to_list(self):
        def build(shape, values):
            if len(shape) == 0:
                return values[0]
            if len(shape) == 1:
                return list(values)
            step = prod(shape[1:])
            return [build(shape[1:], values[i * step:(i + 1) * step]) for i in range(shape[0])]

        return build(self.shape, list(self.data))

    def _normalize_integer(self, index, size):
        if not isinstance(index, int) or isinstance(index, bool):
            raise TypeError("Array indices must be integers or slices")
        if index < 0:
            index += size
        if index < 0 or index >= size:
            raise IndexError("Array index out of range")
        return index

    def __getitem__(self, key):
        if self.ndim == 0:
            if key == () or key is Ellipsis:
                return self.data[0]
            raise IndexError("A scalar array has no dimensions to index")
        if not isinstance(key, tuple):
            key = (key,)
        if len(key) > self.ndim:
            raise IndexError("Too many indices for array")
        key = key + (slice(None),) * (self.ndim - len(key))
        selections = []
        output_shape = []
        integer_dimensions = []
        for dimension, index in enumerate(key):
            size = self.shape[dimension]
            if isinstance(index, int) and not isinstance(index, bool):
                selected = [self._normalize_integer(index, size)]
                integer_dimensions.append(True)
            elif isinstance(index, slice):
                selected = list(range(*index.indices(size)))
                integer_dimensions.append(False)
                output_shape.append(len(selected))
            else:
                raise TypeError("Array indices must be integers or slices")
            selections.append(selected)
        result = []
        for coordinates in product(*selections):
            result.append(self.data[_flat_index(coordinates, self.shape)])
        if all(integer_dimensions):
            return result[0]
        return Array(result, tuple(output_shape))

    def __iter__(self):
        if self.ndim == 0:
            raise TypeError("Iteration over a scalar array is not possible")
        if self.ndim == 1:
            return iter(list(self.data))
        return (self[index] for index in range(self.shape[0]))

    def __len__(self):
        if self.ndim == 0:
            raise TypeError("len() of a scalar array is not defined")
        return self.shape[0]

    def __bool__(self):
        if self.size != 1:
            raise ValueError("The truth value of an array with more than one value is ambiguous")
        return bool(self.data[0])

    def row(self, index):
        if self.ndim != 2:
            raise ValueError("row() needs a 2-D array")
        return self[index]

    def column(self, index):
        if self.ndim != 2:
            raise ValueError("column() needs a 2-D array")
        return self[:, index]

    def __add__(self, other):
        from .operations import add
        return add(self, other)

    def __radd__(self, other):
        return self.__add__(other)

    def __sub__(self, other):
        from .operations import subtract
        return subtract(self, other)

    def __rsub__(self, other):
        from .operations import subtract
        return subtract(other, self)

    def __mul__(self, other):
        from .operations import multiply
        return multiply(self, other)

    def __rmul__(self, other):
        return self.__mul__(other)

    def __truediv__(self, other):
        from .operations import divide
        return divide(self, other)

    def __rtruediv__(self, other):
        from .operations import divide
        return divide(other, self)

    def __neg__(self):
        return self * -1

    def __abs__(self):
        from .operations import absolute
        return absolute(self)

    def __eq__(self, other):
        from .operations import equal
        return equal(self, other)

    def __ne__(self, other):
        from .operations import not_equal
        return not_equal(self, other)

    def __lt__(self, other):
        from .operations import less
        return less(self, other)

    def __le__(self, other):
        from .operations import less_equal
        return less_equal(self, other)

    def __gt__(self, other):
        from .operations import greater
        return greater(self, other)

    def __ge__(self, other):
        from .operations import greater_equal
        return greater_equal(self, other)

    __hash__ = None

    def __repr__(self):
        return f"Array({self.to_list()!r}, shape={self.shape})"

    def __str__(self):
        return str(self.to_list())
