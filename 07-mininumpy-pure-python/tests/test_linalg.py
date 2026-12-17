import random
import unittest

from mininum import Array
from mininum import linalg


class TestLinalg(unittest.TestCase):
    def test_dot(self):
        self.assertEqual(linalg.dot([1, 2, 3], [4, 5, 6]), 32)
        self.assertEqual(linalg.dot(Array([1.5]), Array([2])), 3.0)
        with self.assertRaises(ValueError):
            linalg.dot([1, 2], [1, 2, 3])

    def test_matrix_add(self):
        self.assertEqual(linalg.matrix_add([[1, 2], [3, 4]], [[10, 20], [30, 40]]).to_list(), [[11, 22], [33, 44]])
        with self.assertRaises(ValueError):
            linalg.matrix_add([[1, 2], [3, 4]], [[1, 2]])

    def test_transpose(self):
        result = linalg.transpose([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(result.shape, (3, 2))
        self.assertEqual(result.to_list(), [[1, 4], [2, 5], [3, 6]])

    def test_matrix_vector(self):
        self.assertEqual(linalg.matvec([[1, 2], [3, 4]], [5, 6]).to_list(), [17, 39])
        with self.assertRaises(ValueError):
            linalg.matvec([[1, 2], [3, 4]], [5, 6, 7])

    def test_matrix_multiply_variants(self):
        a = [[1, 2, 3], [4, 5, 6]]
        b = [[7, 8], [9, 10], [11, 12]]
        expected = [[58, 64], [139, 154]]
        self.assertEqual(linalg.matmul(a, b).to_list(), expected)
        self.assertEqual(linalg.matmul_ikj(a, b).to_list(), expected)
        self.assertEqual(linalg.matmul_blocked(a, b, block_size=1).to_list(), expected)
        self.assertEqual(linalg.matmul_blocked(a, b, block_size=2).to_list(), expected)

    def test_matrix_multiply_randomized_variants_agree(self):
        generator = random.Random(9)
        a = [[generator.randint(-9, 9) for _ in range(3)] for _ in range(3)]
        b = [[generator.randint(-9, 9) for _ in range(3)] for _ in range(3)]
        reference = [[sum(a[i][r] * b[r][j] for r in range(3)) for j in range(3)] for i in range(3)]
        self.assertEqual(linalg.matmul(a, b).to_list(), reference)
        self.assertEqual(linalg.matmul_ikj(a, b).to_list(), reference)
        self.assertEqual(linalg.matmul_blocked(a, b, block_size=2).to_list(), reference)

    def test_identity_and_diagonal(self):
        self.assertEqual(linalg.identity(3).to_list(), [[1, 0, 0], [0, 1, 0], [0, 0, 1]])
        self.assertEqual(linalg.diagonal([[1, 2, 3], [4, 5, 6]]).to_list(), [1, 5])
        self.assertEqual(linalg.identity(0).shape, (0, 0))

    def test_zero_sized_matrix_dimensions(self):
        a = Array([], shape=(2, 0))
        b = Array([], shape=(0, 3))
        for multiply in (linalg.matmul, linalg.matmul_ikj, linalg.matmul_blocked):
            result = multiply(a, b)
            self.assertEqual(result.shape, (2, 3))
            self.assertEqual(result.to_list(), [[0, 0, 0], [0, 0, 0]])

    def test_invalid_dimensions(self):
        with self.assertRaises(ValueError):
            linalg.matmul([[1, 2]], [[1, 2]])
        with self.assertRaises(ValueError):
            linalg.matmul_blocked([[1]], [[1]], block_size=0)
        with self.assertRaises(ValueError):
            linalg.transpose([1, 2, 3])
        with self.assertRaises(ValueError):
            linalg.identity(-1)


if __name__ == "__main__":
    unittest.main()
