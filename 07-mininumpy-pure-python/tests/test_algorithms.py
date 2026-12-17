import random
import unittest

from mininum import Array
from mininum import algorithms as alg


class CountingSequence:
    """A read-only sequence that counts element reads and forbids iteration."""

    def __init__(self, values):
        self._values = list(values)
        self.reads = 0

    def __len__(self):
        return len(self._values)

    def __getitem__(self, index):
        self.reads += 1
        return self._values[index]

    def __iter__(self):
        raise AssertionError("iterating over the whole sequence is not allowed here")


class TestAlgorithms(unittest.TestCase):
    def test_search(self):
        data = [5, 3, 9, 1, 7]
        self.assertEqual(alg.linear_search(data, 9), 2)
        self.assertEqual(alg.linear_search(data, 4), -1)
        self.assertEqual(alg.linear_search(Array([2, 2, 2]), 2), 0)
        ordered = [1, 3, 5, 7, 9]
        self.assertEqual(alg.binary_search(ordered, 7), 3)
        self.assertEqual(alg.binary_search(Array(ordered), 1), 0)
        self.assertEqual(alg.binary_search(ordered, 4), -1)
        self.assertEqual(alg.binary_search([], 4), -1)

    def test_binary_search_uses_logarithmic_indexing(self):
        for target in (-1, 0, 511, 512.5, 1023, 5000):
            sequence = CountingSequence(range(1024))
            alg.binary_search(sequence, target)
            self.assertLessEqual(sequence.reads, 11, f"target {target}: {sequence.reads} reads")

    def test_sorts(self):
        data = [5, 1, 4, 2, 8, 2]
        expected = [1, 2, 2, 4, 5, 8]
        for sort in (alg.bubble_sort, alg.merge_sort, alg.quicksort):
            self.assertEqual(sort(data).to_list(), expected)
            self.assertEqual(data, [5, 1, 4, 2, 8, 2], "input must not be modified")
        self.assertEqual(alg.quicksort([]).to_list(), [])
        self.assertEqual(alg.quicksort([3]).to_list(), [3])
        self.assertEqual(alg.quicksort([7] * 2000).to_list(), [7] * 2000)
        self.assertEqual(alg.quicksort(list(range(1000, 0, -1))).to_list(), list(range(1, 1001)))

    def test_sort_property(self):
        generator = random.Random(73)
        for _ in range(30):
            data = [generator.randint(-50, 50) for _ in range(generator.randint(0, 60))]
            for sort in (alg.bubble_sort, alg.merge_sort, alg.quicksort):
                self.assertEqual(sort(data).to_list(), sorted(data))

    def test_selection(self):
        data = [9, 1, 8, 2, 7, 3, 6, 4, 5, 5]
        ordered = sorted(data)
        for k in range(len(data)):
            self.assertEqual(alg.quickselect(data, k), ordered[k])
        self.assertEqual(alg.quickselect(data, -1), 9)
        self.assertEqual(alg.top_k(data, 3).to_list(), [9, 8, 7])
        self.assertEqual(alg.top_k(data, 0).to_list(), [])
        self.assertEqual(alg.top_k(data, len(data)).to_list(), sorted(data, reverse=True))
        with self.assertRaises(IndexError):
            alg.quickselect(data, 10)
        with self.assertRaises(ValueError):
            alg.top_k(data, 11)

    def test_hash_operations(self):
        data = [3, 1, 3, 2, 1, 3]
        self.assertEqual(alg.unique(data).to_list(), [3, 1, 2])
        self.assertEqual(alg.duplicates(data).to_list(), [3, 1])
        self.assertEqual(alg.frequency(data), {3: 3, 1: 2, 2: 1})
        self.assertTrue(alg.contains(data, 2))
        self.assertFalse(alg.contains(data, 5))
        self.assertEqual(alg.group_by([1, 2, 3, 4, 5], lambda value: value % 2), {1: [1, 3, 5], 0: [2, 4]})
        self.assertEqual(alg.pair_sum([4, 7, 1, 9], 10), (1, 9))
        self.assertEqual(alg.pair_sum([5, 5], 10), (5, 5))
        self.assertIsNone(alg.pair_sum([5], 10))

    def test_prefix_operations(self):
        prefix = alg.prefix_sum([2, 3, 4, 5])
        self.assertEqual(prefix.to_list(), [0, 2, 5, 9, 14])
        self.assertEqual(alg.range_sum(prefix, 1, 4), 12)
        self.assertEqual(alg.range_sum(prefix, 2, 2), 0)
        self.assertEqual(alg.cumulative_sum([2, 3, 4, 5]).to_list(), [2, 5, 9, 14])
        self.assertEqual(alg.difference_array([2, 5, 9, 14]).to_list(), [2, 3, 4, 5])
        self.assertEqual(alg.difference_array([]).to_list(), [])

    def test_range_sum_uses_constant_time_indexing(self):
        sequence = CountingSequence(alg.prefix_sum(range(1000)).data)
        self.assertEqual(alg.range_sum(sequence, 10, 990), sum(range(10, 990)))
        self.assertEqual(sequence.reads, 2)

    def test_range_query_validation(self):
        prefix = alg.prefix_sum([1, 2, 3])
        with self.assertRaises(TypeError):
            alg.range_sum(prefix, 0.0, 2)
        with self.assertRaises(TypeError):
            alg.range_sum(prefix, True, 2)
        with self.assertRaises(IndexError):
            alg.range_sum(prefix, 0, 4)
        with self.assertRaises(IndexError):
            alg.range_sum(prefix, 2, 1)
        with self.assertRaises(IndexError):
            alg.range_sum(prefix, -1, 1)

    def test_windows(self):
        data = [1, 2, 3, 4, 5]
        self.assertEqual(alg.moving_sum(data, 3).to_list(), [6, 9, 12])
        self.assertEqual(alg.moving_average(data, 2).to_list(), [1.5, 2.5, 3.5, 4.5])
        self.assertEqual(alg.sliding_window_max([1, 3, 2, 5, 4, 1], 3).to_list(), [3, 5, 5, 5])
        self.assertEqual(alg.moving_sum(data, 5).to_list(), [15])
        for bad_window in (0, 6, True, 2.0):
            with self.assertRaises(ValueError):
                alg.moving_sum(data, bad_window)

    def test_naive_and_optimized_pairs(self):
        generator = random.Random(11)
        for _ in range(20):
            data = [generator.randint(-20, 20) for _ in range(generator.randint(1, 50))]
            window = generator.randint(1, len(data))
            target = generator.randint(-30, 30)
            self.assertEqual(alg.moving_sum(data, window).to_list(), alg.moving_sum_naive(data, window).to_list())
            fast = alg.moving_average(data, window).data
            slow = alg.moving_average_naive(data, window).data
            self.assertTrue(all(abs(a - b) < 1e-9 for a, b in zip(fast, slow)))
            self.assertEqual(alg.pair_sum(data, target), alg.pair_sum_naive(data, target))
            self.assertEqual(alg.merge_sort(data).to_list(), alg.bubble_sort(data).to_list())
            queries = [tuple(sorted((generator.randint(0, len(data)), generator.randint(0, len(data))))) for _ in range(10)]
            self.assertEqual(alg.range_sums(data, queries).to_list(), alg.range_sums_naive(data, queries).to_list())

    def test_three_duplicate_detection_strategies_agree(self):
        generator = random.Random(5)
        for _ in range(30):
            data = [generator.randint(0, 15) for _ in range(generator.randint(0, 40))]
            hashed = alg.unique(data).to_list()
            self.assertEqual(alg.unique_naive(data).to_list(), hashed)
            self.assertEqual(alg.unique_sorted(data).to_list(), sorted(hashed))


if __name__ == "__main__":
    unittest.main()
