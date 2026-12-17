import math
import unittest

from mininum import Array
from mininum import statistics as st


class TestStatistics(unittest.TestCase):
    def test_basic_statistics(self):
        data = Array([1, 2, 3, 4, 5])
        self.assertEqual(st.sum(data), 15)
        self.assertEqual(st.min(data), 1)
        self.assertEqual(st.max(data), 5)
        self.assertEqual(st.mean(data), 3)
        self.assertEqual(st.median(data), 3)
        self.assertEqual(st.median_select(data), 3)
        self.assertAlmostEqual(st.variance(data), 2.0)
        self.assertAlmostEqual(st.standard_deviation(data), math.sqrt(2.0))

    def test_even_median_and_sample_variance(self):
        self.assertEqual(st.median([4, 1, 3, 2]), 2.5)
        self.assertEqual(st.median_select([4, 1, 3, 2]), 2.5)
        self.assertAlmostEqual(st.variance([2, 4, 6], sample=True), 4.0)
        self.assertAlmostEqual(st.variance([2, 4, 6]), 8 / 3)
        self.assertAlmostEqual(st.standard_deviation([2, 4, 6], sample=True), 2.0)
        with self.assertRaises(ValueError):
            st.variance([5], sample=True)

    def test_welford_is_more_stable_for_large_offsets(self):
        data = [1e12 + value for value in range(1, 6)]
        self.assertEqual(st.variance(data), 2.0)
        self.assertGreater(abs(st.variance_naive(data) - 2.0), 1.0)

    def test_extreme_finite_values(self):
        data = [1e308, -1e308, 1e308, -1e308]
        self.assertTrue(math.isfinite(st.mean(data)))
        self.assertTrue(math.isfinite(st.median(data)))
        self.assertTrue(math.isfinite(st.standard_deviation(data)))
        self.assertEqual(st.standard_deviation(data), 1e308)
        self.assertEqual(st.mean([1e308, 1e308]), 1e308)
        self.assertEqual(st.variance(data), math.inf)

    def test_positions_and_counts(self):
        data = [4, 1, 7, 1, 7]
        self.assertEqual(st.argmin(data), 1)
        self.assertEqual(st.argmax(data), 2)
        self.assertEqual(st.count(data, 7), 2)
        self.assertEqual(st.unique(data).to_list(), [4, 1, 7])

    def test_describe(self):
        summary = st.describe([1, 2, 3, 4, 5])
        self.assertEqual(set(summary), {"count", "sum", "mean", "median", "variance", "std", "min", "max"})
        self.assertEqual(summary["count"], 5)
        self.assertEqual(summary["sum"], 15)
        self.assertEqual(summary["median"], 3)
        self.assertAlmostEqual(summary["variance"], 2.0)

    def test_empty_data(self):
        self.assertEqual(st.sum([]), 0)
        for function in (st.mean, st.variance, st.median, st.min, st.max, st.describe):
            with self.assertRaises(ValueError):
                function([])


if __name__ == "__main__":
    unittest.main()
