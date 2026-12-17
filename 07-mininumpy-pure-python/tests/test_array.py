import os
import tempfile
import unittest

from mininum import Array


class TestArray(unittest.TestCase):
    def test_construction(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(array.shape, (2, 3))
        self.assertEqual(array.size, 6)
        self.assertEqual(array.ndim, 2)
        self.assertEqual(array.to_list(), [[1, 2, 3], [4, 5, 6]])
        self.assertEqual(Array(7).shape, ())
        self.assertEqual(Array([]).shape, (0,))
        self.assertEqual(Array([1, 2, 3, 4], shape=(2, 2)).to_list(), [[1, 2], [3, 4]])

    def test_flat_storage(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(array.data, [1, 2, 3, 4, 5, 6])
        self.assertEqual(array.strides, (3, 1))

    def test_general_dimensional_strides(self):
        block = Array(list(range(24)), shape=(2, 3, 4))
        self.assertEqual(block.strides, (12, 4, 1))
        self.assertEqual(block[1, 2, 3], 23)
        self.assertEqual(block[1, 0, 2], 1 * 12 + 0 * 4 + 2)
        self.assertEqual(Array(5).strides, ())

    def test_array_truth_value(self):
        self.assertTrue(bool(Array([3])))
        self.assertFalse(bool(Array([0])))
        with self.assertRaises(ValueError):
            bool(Array([]))
        with self.assertRaises(ValueError):
            bool(Array([1, 2]))

    def test_indexing(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(array[1, 2], 6)
        self.assertEqual(array[-1, -1], 6)
        self.assertEqual(array[0].to_list(), [1, 2, 3])
        self.assertEqual(array[:, 1].to_list(), [2, 5])
        self.assertEqual(array[0:2, 1:3].to_list(), [[2, 3], [5, 6]])
        self.assertEqual(Array([1, 2, 3, 4, 5])[::2].to_list(), [1, 3, 5])
        self.assertEqual(Array(9)[()], 9)

    def test_row_column(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(array.row(1).to_list(), [4, 5, 6])
        self.assertEqual(array.column(0).to_list(), [1, 4])
        with self.assertRaises(ValueError):
            Array([1, 2, 3]).row(0)

    def test_reshape_and_flatten(self):
        array = Array(list(range(6)))
        self.assertEqual(array.reshape(2, 3).to_list(), [[0, 1, 2], [3, 4, 5]])
        self.assertEqual(array.reshape((3, -1)).shape, (3, 2))
        self.assertEqual(array.reshape(2, 3).flatten().to_list(), [0, 1, 2, 3, 4, 5])
        with self.assertRaises(ValueError):
            array.reshape(4, -1)
        with self.assertRaises(ValueError):
            array.reshape(-1, -1)

    def test_storage_invariant_is_protected(self):
        array = Array([1, 2, 3])
        with self.assertRaises(TypeError):
            array.data.append(4)
        with self.assertRaises(TypeError):
            del array.data[0]
        with self.assertRaises(TypeError):
            array.data.pop()
        with self.assertRaises(ValueError):
            array.data[0:2] = [9]
        with self.assertRaises(AttributeError):
            array.shape = (1, 3)
        array.data[0] = 9
        array.data[1:3] = [7, 8]
        self.assertEqual(array.to_list(), [9, 7, 8])
        self.assertEqual(len(array.data), 3)

    def test_copy(self):
        original = Array([[1, 2], [3, 4]])
        duplicate = original.copy()
        duplicate.data[0] = 100
        self.assertEqual(original[0, 0], 1)
        piece = original[:, 0]
        piece.data[0] = -1
        self.assertEqual(original[0, 0], 1)

    def test_mean(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        self.assertEqual(array.mean(), 3.5)
        self.assertEqual(array.mean(axis=0).to_list(), [2.5, 3.5, 4.5])
        self.assertEqual(array.mean(axis=1).to_list(), [2.0, 5.0])
        self.assertEqual(array.mean(axis=-1).to_list(), [2.0, 5.0])
        block = Array(list(range(24)), shape=(2, 3, 4))
        self.assertEqual(block.mean(axis=0).to_list()[0], [6.0, 7.0, 8.0, 9.0])
        self.assertEqual(Array([1, 2, 3]).mean(axis=0), 2.0)
        for bad_axis in (2, -3):
            with self.assertRaises(ValueError):
                array.mean(axis=bad_axis)
        with self.assertRaises(TypeError):
            array.mean(axis=1.0)
        with self.assertRaises(ValueError):
            Array([]).mean()

    def test_from_csv(self):
        with tempfile.TemporaryDirectory() as folder:
            path = os.path.join(folder, "data.csv")
            with open(path, "w", encoding="utf-8") as file:
                file.write("name,value\na,1\nb,2.5\nc,4\n")
            column = Array.from_csv(path, column="value")
        self.assertEqual(column.to_list(), [1, 2.5, 4])
        self.assertEqual(column.shape, (3,))

    def test_invalid_shape(self):
        with self.assertRaises(ValueError):
            Array([1, 2, 3], shape=(2, 2))
        with self.assertRaises(ValueError):
            Array([[1, 2], [3]])
        with self.assertRaises(ValueError):
            Array([1], shape=True)
        with self.assertRaises(ValueError):
            Array([1, 2], shape=(2, -1))

    def test_index_errors(self):
        array = Array([[1, 2, 3], [4, 5, 6]])
        with self.assertRaises(IndexError):
            array[2, 0]
        with self.assertRaises(IndexError):
            array[0, -4]
        with self.assertRaises(IndexError):
            array[0, 0, 0]
        with self.assertRaises(TypeError):
            array[0.5]
        with self.assertRaises(IndexError):
            Array(3)[0]


if __name__ == "__main__":
    unittest.main()
