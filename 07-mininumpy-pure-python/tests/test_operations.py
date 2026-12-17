import random
import unittest

from mininum import Array
from mininum import operations


class TestOperations(unittest.TestCase):
    def test_arithmetic(self):
        a = Array([1, 2, 3])
        b = Array([4, 5, 6])
        self.assertEqual((a + b).to_list(), [5, 7, 9])
        self.assertEqual((b - a).to_list(), [3, 3, 3])
        self.assertEqual((a * 2).to_list(), [2, 4, 6])
        self.assertEqual((b / 2).to_list(), [2.0, 2.5, 3.0])
        self.assertEqual((-a).to_list(), [-1, -2, -3])

    def test_reverse_operations(self):
        a = Array([1, 2, 3])
        self.assertEqual((10 - a).to_list(), [9, 8, 7])
        self.assertEqual((12 / a).to_list(), [12.0, 6.0, 4.0])
        self.assertEqual((5 + a).to_list(), [6, 7, 8])
        self.assertEqual((3 * a).to_list(), [3, 6, 9])

    def test_broadcasting(self):
        matrix = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual((matrix + Array([10, 20, 30])).to_list(), [[11, 22, 33], [14, 25, 36]])
        column = Array([[1], [2]])
        self.assertEqual((column + Array([10, 20, 30])).to_list(), [[11, 21, 31], [12, 22, 32]])
        self.assertEqual((column + Array([10, 20, 30])).shape, (2, 3))

    def test_comparisons(self):
        a = Array([1, 2, 3])
        self.assertEqual((a == 2).to_list(), [False, True, False])
        self.assertEqual((a != 2).to_list(), [True, False, True])
        self.assertEqual((a < 2).to_list(), [True, False, False])
        self.assertEqual((a <= 2).to_list(), [True, True, False])
        self.assertEqual((a > 2).to_list(), [False, False, True])
        self.assertEqual((a >= 2).to_list(), [False, True, True])
        self.assertEqual(operations.absolute(Array([-1, 2, -3])).to_list(), [1, 2, 3])
        self.assertEqual(abs(Array([-1.5])).to_list(), [1.5])

    def test_three_dimensional_broadcasting(self):
        block = Array(list(range(12)), shape=(2, 2, 3))
        result = block + Array([100, 200, 300])
        self.assertEqual(result.shape, (2, 2, 3))
        self.assertEqual(result[1, 1, 2], 11 + 300)
        self.assertEqual(result[0, 1, 0], 3 + 100)

    def test_addition_sum_identity(self):
        generator = random.Random(2026)
        for size in range(1, 40):
            left = [generator.randint(-1000, 1000) for _ in range(size)]
            right = [generator.randint(-1000, 1000) for _ in range(size)]
            total = Array(left) + Array(right)
            self.assertEqual(sum(total.data), sum(left) + sum(right))

    def test_shape_error(self):
        with self.assertRaises(ValueError):
            Array([1, 2]) + Array([1, 2, 3])
        with self.assertRaises(ValueError):
            Array([[1, 2, 3], [4, 5, 6]]) + Array([1, 2])

    def test_division_by_zero(self):
        with self.assertRaises(ZeroDivisionError):
            Array([1, 2]) / Array([1, 0])
        with self.assertRaises(ZeroDivisionError):
            Array([1, 2]) / 0


if __name__ == "__main__":
    unittest.main()
