import math
import os
import tempfile
import unittest

from mininum import Array
from mininum import io


class TestIO(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.folder.cleanup()

    def write(self, text, name="data.csv"):
        path = os.path.join(self.folder.name, name)
        with open(path, "w", encoding="utf-8", newline="") as file:
            file.write(text)
        return path

    def test_csv_column(self):
        path = self.write("year,kwh\n2019,100\n2020,\n2021,2.5\n")
        self.assertEqual(io.load_csv(path, column="kwh").to_list(), [100, None, 2.5])
        self.assertEqual(io.load_csv(path, column=0).to_list(), [2019, 2020, 2021])
        with self.assertRaises(KeyError):
            io.load_csv(path, column="missing")

    def test_csv_short_rows_are_padded_with_missing_values(self):
        path = self.write("a,b,c\n1,2,3\n4,5\n")
        self.assertEqual(io.load_csv(path).to_list(), [[1, 2, 3], [4, 5, None]])

    def test_csv_extra_fields_are_rejected(self):
        path = self.write("a,b\n1,2\n3,4,5\n")
        with self.assertRaisesRegex(ValueError, "Line 3"):
            io.load_csv(path)

    def test_csv_duplicate_headers_are_rejected(self):
        path = self.write("a,a\n1,2\n")
        with self.assertRaises(ValueError):
            io.load_csv(path)

    def test_csv_without_header(self):
        path = self.write("1,2\n3,4\n")
        self.assertEqual(io.load_csv(path, has_header=False).to_list(), [[1, 2], [3, 4]])
        self.assertEqual(io.load_csv(path, column=1, has_header=False).to_list(), [2, 4])

    def test_save_and_load(self):
        table = Array([[1, 2.5, 3], [4, 5, 6]])
        path = os.path.join(self.folder.name, "out.csv")
        io.save_csv(table, path, header=["a", "b", "c"])
        self.assertEqual(io.load_csv(path).to_list(), table.to_list())
        io.save_csv([7, 8, 9], path, header=["x"])
        self.assertEqual(io.load_csv(path, column="x").to_list(), [7, 8, 9])

    def test_cleaning(self):
        data = [1, None, 3, "  ", 5]
        self.assertTrue(io.is_missing(None))
        self.assertTrue(io.is_missing("   "))
        self.assertFalse(io.is_missing(0))
        self.assertEqual(io.drop_missing(data).to_list(), [1, 3, 5])
        self.assertEqual(io.fill_missing(data).to_list(), [1, 3, 3, 3, 5])
        self.assertEqual(io.fill_missing([1, None, 2, 10], "median").to_list(), [1, 2, 2, 10])
        self.assertEqual(io.fill_missing(data, 0).to_list(), [1, 0, 3, 0, 5])

    def test_fill_missing_returns_unchanged_non_numeric_data_when_nothing_is_missing(self):
        self.assertEqual(io.fill_missing(["a", "b"]).to_list(), ["a", "b"])
        with self.assertRaises(ValueError):
            io.fill_missing(["a", None])

    def test_all_missing_cannot_be_filled(self):
        with self.assertRaises(ValueError):
            io.fill_missing([None, " "])

    def test_transformations(self):
        self.assertEqual(io.filter_values([1, -2, 3], lambda value: value > 0).to_list(), [1, 3])
        self.assertEqual(io.map_values([1, 2], lambda value: value * 10).to_list(), [10, 20])
        self.assertEqual(io.normalize([2, 4, 10]).to_list(), [0.0, 0.25, 1.0])
        self.assertEqual(io.normalize([5, 5]).to_list(), [0.0, 0.0])
        self.assertEqual(io.normalize([]).to_list(), [])
        scores = io.z_score([2, 4, 4, 4, 5, 5, 7, 9]).data
        self.assertAlmostEqual(scores[-1], 2.0)
        self.assertEqual(io.z_score([3, 3, 3]).to_list(), [0.0, 0.0, 0.0])
        extreme = io.normalize([-1e308, 1e308]).data
        self.assertEqual(extreme, [0.0, 1.0])

    def test_invalid_numbers(self):
        data = [1, float("nan"), float("inf"), "text", None, True, 2.5]
        self.assertEqual(io.remove_invalid_numbers(data).to_list(), [1, 2.5])

    def test_scaling_rejects_unrepresentable_integers(self):
        with self.assertRaises(ValueError):
            io.normalize([1, 10 ** 1000])
        with self.assertRaises(ValueError):
            io.z_score([1, 10 ** 1000])

    def test_scaling_rejects_non_numeric_values(self):
        for bad in (["a", 1], [1, math.inf], [1, None]):
            with self.assertRaises(ValueError):
                io.normalize(bad)
            with self.assertRaises(ValueError):
                io.z_score(bad)


if __name__ == "__main__":
    unittest.main()
