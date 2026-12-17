from .array import Array


def _matrix_values(matrix):
    if not isinstance(matrix, Array):
        matrix = Array(matrix)
    if matrix.ndim != 2:
        raise ValueError("A matrix must be a 2-D array")
    return matrix


def dot(vector_a, vector_b):
    a = vector_a if isinstance(vector_a, Array) else Array(vector_a)
    b = vector_b if isinstance(vector_b, Array) else Array(vector_b)
    if a.ndim != 1 or b.ndim != 1:
        raise ValueError("dot() needs two 1-D vectors")
    if a.size != b.size:
        raise ValueError("dot() needs vectors of the same length")
    total = 0
    for value_a, value_b in zip(a.data, b.data):
        total += value_a * value_b
    return total


def matrix_add(matrix_a, matrix_b):
    a = _matrix_values(matrix_a)
    b = _matrix_values(matrix_b)
    if a.shape != b.shape:
        raise ValueError("matrix_add() needs two matrices of the same shape")
    return a + b


def transpose(matrix):
    a = _matrix_values(matrix)
    rows, columns = a.shape
    result = []
    for column in range(columns):
        for row in range(rows):
            result.append(a[row, column])
    return Array(result, (columns, rows))


def matvec(matrix, vector):
    a = _matrix_values(matrix)
    x = vector if isinstance(vector, Array) else Array(vector)
    rows, columns = a.shape
    if x.ndim != 1 or x.size != columns:
        raise ValueError("matvec() needs a vector whose length equals the number of matrix columns")
    result = []
    for row in range(rows):
        total = 0
        for column in range(columns):
            total += a[row, column] * x.data[column]
        result.append(total)
    return Array(result)


def _check_multiplication(a, b):
    rows, shared = a.shape
    shared_b, columns = b.shape
    if shared != shared_b:
        raise ValueError(f"Cannot multiply {a.shape} by {b.shape}: inner sizes differ")
    return rows, shared, columns


def matmul(matrix_a, matrix_b):
    """Textbook i-j-k triple loop: C[i,j] = sum_r A[i,r] B[r,j]."""
    a = _matrix_values(matrix_a)
    b = _matrix_values(matrix_b)
    rows, shared, columns = _check_multiplication(a, b)
    result = []
    for row in range(rows):
        for column in range(columns):
            total = 0
            for index in range(shared):
                total += a[row, index] * b[index, column]
            result.append(total)
    return Array(result, (rows, columns))


def matmul_ikj(matrix_a, matrix_b):
    """Same product with the loops in i-k-j order: A[i,k] is read once per (i, k)."""
    a = _matrix_values(matrix_a)
    b = _matrix_values(matrix_b)
    rows, shared, columns = _check_multiplication(a, b)
    result = [0] * (rows * columns)
    for row in range(rows):
        for index in range(shared):
            value = a[row, index]
            for column in range(columns):
                result[row * columns + column] += value * b[index, column]
    return Array(result, (rows, columns))


def matmul_blocked(matrix_a, matrix_b, block_size=32):
    """Same product computed tile by tile (block_size x block_size), i-k-j inside each tile."""
    a = _matrix_values(matrix_a)
    b = _matrix_values(matrix_b)
    if not isinstance(block_size, int) or isinstance(block_size, bool) or block_size < 1:
        raise ValueError("block_size must be a positive integer")
    rows, shared, columns = _check_multiplication(a, b)
    result = [0] * (rows * columns)
    for row_start in range(0, rows, block_size):
        row_end = min(row_start + block_size, rows)
        for index_start in range(0, shared, block_size):
            index_end = min(index_start + block_size, shared)
            for column_start in range(0, columns, block_size):
                column_end = min(column_start + block_size, columns)
                for row in range(row_start, row_end):
                    for index in range(index_start, index_end):
                        value = a[row, index]
                        for column in range(column_start, column_end):
                            result[row * columns + column] += value * b[index, column]
    return Array(result, (rows, columns))


def identity(size):
    if not isinstance(size, int) or isinstance(size, bool) or size < 0:
        raise ValueError("size must be a non-negative integer")
    result = []
    for row in range(size):
        for column in range(size):
            result.append(1 if row == column else 0)
    return Array(result, (size, size))


def diagonal(matrix):
    a = _matrix_values(matrix)
    return Array([a[index, index] for index in range(min(a.shape))])
