import math
import sys
import unittest

from mininum import Array
from mininum import plot

try:
    import matplotlib
    matplotlib.use("Agg")
    HAVE_MATPLOTLIB = True
except ImportError:
    HAVE_MATPLOTLIB = False


class TestPlot(unittest.TestCase):
    def test_histogram_data(self):
        centers, counts, edges = plot.histogram_data([0, 1, 2, 3, 4], bins=2)
        self.assertEqual(counts.to_list(), [2, 3])
        self.assertEqual(edges.to_list(), [0.0, 2.0, 4.0])
        self.assertEqual(centers.to_list(), [1.0, 3.0])

    def test_constant_histogram(self):
        centers, counts, edges = plot.histogram_data([7, 7, 7], bins=4)
        self.assertEqual(sum(counts.data), 3)
        self.assertEqual(len([count for count in counts.data if count]), 1)
        self.assertTrue(all(edges.data[i] < edges.data[i + 1] for i in range(4)))

    def test_histogram_floating_point_bin_boundary(self):
        value = 0.7 - 0.4                 # 0.29999999999999993: naive floor((x - 0) / 1 * 10) gives bin 2
        self.assertLess(value, 0.3)
        _, counts, _ = plot.histogram_data([0.0, value, 1.0], bins=10)
        self.assertEqual(counts.data[3], 1)
        self.assertEqual(counts.data[2], 0)

    def test_histogram_rejects_non_finite_values(self):
        for bad in ([1, math.nan], [1, math.inf], [-math.inf]):
            with self.assertRaises(ValueError):
                plot.histogram_data(bad)

    def test_histogram_extreme_finite_range(self):
        centers, counts, edges = plot.histogram_data([-1e308, 0.0, 1e308], bins=2)
        self.assertEqual(counts.to_list(), [1, 2])
        self.assertTrue(all(math.isfinite(value) for value in edges.data + centers.data))

    def test_histogram_large_constant_values(self):
        centers, counts, edges = plot.histogram_data([1e308, 1e308], bins=3)
        self.assertEqual(sum(counts.data), 2)
        self.assertTrue(all(math.isfinite(value) for value in edges.data))

    def test_histogram_float_extremes_and_subnormal_ranges(self):
        largest = sys.float_info.max
        _, counts, edges = plot.histogram_data([largest, math.nextafter(largest, 0)], bins=2)
        self.assertEqual(sum(counts.data), 2)
        self.assertTrue(all(edges.data[i] < edges.data[i + 1] for i in range(2)))
        tiny = math.ulp(0.0)
        _, counts, edges = plot.histogram_data([0.0, tiny], bins=4)
        self.assertEqual(sum(counts.data), 2)
        self.assertTrue(all(edges.data[i] < edges.data[i + 1] for i in range(4)))

    def test_axis_range(self):
        lower, upper = plot.axis_range([0, 10])
        self.assertAlmostEqual(lower, -0.5)
        self.assertAlmostEqual(upper, 10.5)
        self.assertEqual(plot.axis_range([5, 10], include_zero=True)[0], 0.0)
        low, high = plot.axis_range([3, 3])
        self.assertLess(low, 3)
        self.assertGreater(high, 3)
        with self.assertRaises(ValueError):
            plot.axis_range([1, 2], padding=1)

    @unittest.skipUnless(HAVE_MATPLOTLIB, "Matplotlib is not installed")
    def test_plot_renderers_use_calculated_ranges(self):
        import matplotlib.pyplot as plt
        x = [1, 2, 3, 4]
        y = [10, 30, 20, 40]
        for renderer in (plot.line, plot.scatter):
            figure, axis = renderer(x, y, show=False)
            self.assertEqual(axis.get_xlim(), plot.axis_range(x))
            self.assertEqual(axis.get_ylim(), plot.axis_range(y))
            plt.close(figure)
        figure, axis = plot.bar(["a", "b", "c"], [3, 1, 2], show=False)
        self.assertEqual(axis.get_ylim(), plot.axis_range([3, 1, 2], include_zero=True))
        plt.close(figure)
        figure, axis = plot.histogram([0, 1, 2, 3, 4], bins=2, show=False)
        self.assertEqual(axis.get_xlim(), (0.0, 4.0))
        self.assertEqual(axis.get_ylim()[0], 0)
        plt.close(figure)

    def test_plot_rejects_non_vector_arrays(self):
        with self.assertRaises(ValueError):
            plot.line(Array([[1, 2], [3, 4]]), [1, 2])
        with self.assertRaises(ValueError):
            plot.histogram_data(Array([[1, 2], [3, 4]]))

    def test_invalid_bins(self):
        for bad in (0, -1, True, 2.5):
            with self.assertRaises(ValueError):
                plot.histogram_data([1, 2, 3], bins=bad)


if __name__ == "__main__":
    unittest.main()
