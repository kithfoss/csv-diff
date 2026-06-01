#!/usr/bin/env python3
"""Tests for csv-diff."""

import io
import json
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

# add tool dir to path
sys.path.insert(0, os.path.dirname(__file__))
from csv_diff import diff_rows, format_human, index_rows, load_csv, main


def write_csv(path, content):
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


class TestLoadCsv(unittest.TestCase):
    def test_basic_load(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("id,name,price\n1,apple,1.00\n2,banana,0.50\n")
            path = f.name
        try:
            rows, fieldnames = load_csv(path)
            self.assertEqual(len(rows), 2)
            self.assertEqual(fieldnames, ["id", "name", "price"])
            self.assertEqual(rows[0]["name"], "apple")
        finally:
            os.unlink(path)

    def test_empty_file(self):
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            f.write("id,name\n")
            path = f.name
        try:
            rows, fieldnames = load_csv(path)
            self.assertEqual(rows, [])
            self.assertEqual(fieldnames, ["id", "name"])
        finally:
            os.unlink(path)

    def test_missing_file_exits(self):
        with self.assertRaises(SystemExit) as ctx:
            load_csv("/nonexistent/path/file.csv")
        self.assertEqual(ctx.exception.code, 2)


class TestIndexRows(unittest.TestCase):
    def test_basic_index(self):
        rows = [{"id": "1", "name": "apple"}, {"id": "2", "name": "banana"}]
        idx = index_rows(rows, "id", "test.csv")
        self.assertIn("1", idx)
        self.assertIn("2", idx)
        self.assertEqual(idx["1"]["name"], "apple")

    def test_missing_key_column_exits(self):
        rows = [{"name": "apple"}]
        with self.assertRaises(SystemExit) as ctx:
            index_rows(rows, "id", "test.csv")
        self.assertEqual(ctx.exception.code, 2)

    def test_duplicate_key_warns(self):
        rows = [{"id": "1", "name": "apple"}, {"id": "1", "name": "pear"}]
        with patch("sys.stderr", new_callable=io.StringIO) as mock_err:
            idx = index_rows(rows, "id", "test.csv")
        self.assertEqual(idx["1"]["name"], "pear")  # last occurrence wins


class TestDiffRows(unittest.TestCase):
    def _make_idx(self, data):
        return {k: v for k, v in data.items()}

    def test_no_diff(self):
        old = {"1": {"id": "1", "name": "apple", "price": "1.00"}}
        new = {"1": {"id": "1", "name": "apple", "price": "1.00"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(added, [])
        self.assertEqual(removed, [])
        self.assertEqual(modified, [])

    def test_added_row(self):
        old = {"1": {"id": "1", "name": "apple"}}
        new = {"1": {"id": "1", "name": "apple"}, "2": {"id": "2", "name": "banana"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["key"], "2")
        self.assertEqual(removed, [])
        self.assertEqual(modified, [])

    def test_removed_row(self):
        old = {"1": {"id": "1", "name": "apple"}, "2": {"id": "2", "name": "banana"}}
        new = {"1": {"id": "1", "name": "apple"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(added, [])
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0]["key"], "2")
        self.assertEqual(modified, [])

    def test_modified_row(self):
        old = {"1": {"id": "1", "name": "apple", "price": "1.00"}}
        new = {"1": {"id": "1", "name": "apple", "price": "1.50"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(added, [])
        self.assertEqual(removed, [])
        self.assertEqual(len(modified), 1)
        self.assertEqual(modified[0]["key"], "1")
        self.assertIn("price", modified[0]["changes"])
        self.assertEqual(modified[0]["changes"]["price"]["old"], "1.00")
        self.assertEqual(modified[0]["changes"]["price"]["new"], "1.50")

    def test_ignore_column(self):
        old = {"1": {"id": "1", "name": "apple", "updated_at": "2024-01-01"}}
        new = {"1": {"id": "1", "name": "apple", "updated_at": "2024-06-01"}}
        added, removed, modified = diff_rows(old, new, {"updated_at"}, "id")
        self.assertEqual(modified, [])

    def test_key_column_not_compared(self):
        # key column change can't happen (it's the identity), but shouldn't show as modified field
        old = {"1": {"id": "1", "name": "apple"}}
        new = {"1": {"id": "1", "name": "pear"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(modified), 1)
        self.assertNotIn("id", modified[0]["changes"])

    def test_multiple_changes(self):
        old = {"1": {"id": "1", "a": "x", "b": "y", "c": "z"}}
        new = {"1": {"id": "1", "a": "X", "b": "Y", "c": "z"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(modified), 1)
        self.assertIn("a", modified[0]["changes"])
        self.assertIn("b", modified[0]["changes"])
        self.assertNotIn("c", modified[0]["changes"])

    def test_all_three_types(self):
        old = {
            "1": {"id": "1", "val": "a"},
            "2": {"id": "2", "val": "b"},
        }
        new = {
            "1": {"id": "1", "val": "A"},  # modified
            "3": {"id": "3", "val": "c"},  # added
            # "2" removed
        }
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(added), 1)
        self.assertEqual(added[0]["key"], "3")
        self.assertEqual(len(removed), 1)
        self.assertEqual(removed[0]["key"], "2")
        self.assertEqual(len(modified), 1)
        self.assertEqual(modified[0]["key"], "1")

    def test_column_in_new_not_old(self):
        old = {"1": {"id": "1", "name": "apple"}}
        new = {"1": {"id": "1", "name": "apple", "price": "1.00"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(modified), 1)
        self.assertIn("price", modified[0]["changes"])
        self.assertEqual(modified[0]["changes"]["price"]["old"], "")
        self.assertEqual(modified[0]["changes"]["price"]["new"], "1.00")

    def test_column_in_old_not_new(self):
        old = {"1": {"id": "1", "name": "apple", "price": "1.00"}}
        new = {"1": {"id": "1", "name": "apple"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual(len(modified), 1)
        self.assertIn("price", modified[0]["changes"])
        self.assertEqual(modified[0]["changes"]["price"]["old"], "1.00")
        self.assertEqual(modified[0]["changes"]["price"]["new"], "")

    def test_sorted_output(self):
        old = {"b": {"id": "b"}, "a": {"id": "a"}}
        new = {"c": {"id": "c"}, "d": {"id": "d"}}
        added, removed, modified = diff_rows(old, new, set(), "id")
        self.assertEqual([x["key"] for x in added], ["c", "d"])
        self.assertEqual([x["key"] for x in removed], ["a", "b"])

    def test_multiple_ignore_columns(self):
        old = {"1": {"id": "1", "a": "x", "b": "y", "c": "z"}}
        new = {"1": {"id": "1", "a": "X", "b": "Y", "c": "Z"}}
        added, removed, modified = diff_rows(old, new, {"a", "b"}, "id")
        self.assertEqual(len(modified), 1)
        self.assertNotIn("a", modified[0]["changes"])
        self.assertNotIn("b", modified[0]["changes"])
        self.assertIn("c", modified[0]["changes"])


class TestFormatHuman(unittest.TestCase):
    def test_no_diff(self):
        out = format_human([], [], [], "id")
        self.assertIn("No differences", out)

    def test_added(self):
        added = [{"key": "3", "row": {"id": "3", "name": "cherry"}}]
        out = format_human(added, [], [], "id")
        self.assertIn("Added", out)
        self.assertIn("id=3", out)
        self.assertIn("cherry", out)
        self.assertIn("+", out)

    def test_removed(self):
        removed = [{"key": "2", "row": {"id": "2", "name": "banana"}}]
        out = format_human([], removed, [], "id")
        self.assertIn("Removed", out)
        self.assertIn("id=2", out)
        self.assertIn("-", out)

    def test_modified(self):
        modified = [{"key": "1", "changes": {"price": {"old": "1.00", "new": "1.50"}}}]
        out = format_human([], [], modified, "id")
        self.assertIn("Modified", out)
        self.assertIn("id=1", out)
        self.assertIn("price", out)
        self.assertIn("1.00", out)
        self.assertIn("1.50", out)
        self.assertIn("~", out)

    def test_singular_plural_added(self):
        added_one = [{"key": "1", "row": {"id": "1"}}]
        out_one = format_human(added_one, [], [], "id")
        self.assertIn("1 row)", out_one)

        added_two = [
            {"key": "1", "row": {"id": "1"}},
            {"key": "2", "row": {"id": "2"}},
        ]
        out_two = format_human(added_two, [], [], "id")
        self.assertIn("2 rows)", out_two)

    def test_all_sections(self):
        added = [{"key": "3", "row": {"id": "3"}}]
        removed = [{"key": "2", "row": {"id": "2"}}]
        modified = [{"key": "1", "changes": {"v": {"old": "a", "new": "b"}}}]
        out = format_human(added, removed, modified, "id")
        self.assertIn("Added", out)
        self.assertIn("Removed", out)
        self.assertIn("Modified", out)


class TestMainIntegration(unittest.TestCase):
    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmpdir)

    def _write(self, name, content):
        path = os.path.join(self.tmpdir, name)
        write_csv(path, content)
        return path

    def test_no_diff_exits_0(self):
        old = self._write("old.csv", "id,name\n1,apple\n2,banana\n")
        new = self._write("new.csv", "id,name\n1,apple\n2,banana\n")
        with self.assertRaises(SystemExit) as ctx:
            with patch("sys.argv", ["csv-diff", old, new, "--key", "id"]):
                main()
        self.assertEqual(ctx.exception.code, 0)

    def test_diff_exits_1(self):
        old = self._write("old.csv", "id,name\n1,apple\n")
        new = self._write("new.csv", "id,name\n1,pear\n")
        with self.assertRaises(SystemExit) as ctx:
            with patch("sys.argv", ["csv-diff", old, new, "--key", "id"]):
                with patch("sys.stdout", new_callable=io.StringIO):
                    main()
        self.assertEqual(ctx.exception.code, 1)

    def test_added_row_human(self):
        old = self._write("old.csv", "id,name\n1,apple\n")
        new = self._write("new.csv", "id,name\n1,apple\n2,banana\n")
        with self.assertRaises(SystemExit):
            with patch("sys.argv", ["csv-diff", old, new, "--key", "id"]):
                with patch("sys.stdout", new_callable=io.StringIO) as mock_out:
                    main()
                output = mock_out.getvalue()
        # re-run to capture output
        with tempfile.NamedTemporaryFile(mode="w", suffix=".csv", delete=False) as f:
            pass
        try:
            buf = io.StringIO()
            with patch("sys.argv", ["csv-diff", old, new, "--key", "id"]):
                with patch("sys.stdout", buf):
                    try:
                        main()
                    except SystemExit:
                        pass
            self.assertIn("Added", buf.getvalue())
            self.assertIn("banana", buf.getvalue())
        finally:
            os.unlink(f.name)

    def test_json_output(self):
        old = self._write("old.csv", "id,name\n1,apple\n2,banana\n")
        new = self._write("new.csv", "id,name\n1,apple\n3,cherry\n")
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "id", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit:
                    pass
        result = json.loads(buf.getvalue())
        self.assertIn("added", result)
        self.assertIn("removed", result)
        self.assertIn("modified", result)
        self.assertIn("summary", result)
        self.assertEqual(result["summary"]["added"], 1)
        self.assertEqual(result["summary"]["removed"], 1)
        self.assertTrue(result["summary"]["has_diff"])

    def test_ignore_column(self):
        old = self._write("old.csv", "id,name,ts\n1,apple,2024-01-01\n")
        new = self._write("new.csv", "id,name,ts\n1,apple,2024-06-01\n")
        buf = io.StringIO()
        with patch(
            "sys.argv",
            ["csv-diff", old, new, "--key", "id", "--ignore", "ts"],
        ):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit as e:
                    exit_code = e.code
        self.assertEqual(exit_code, 0)
        self.assertIn("No differences", buf.getvalue())

    def test_multiple_ignore_columns(self):
        old = self._write("old.csv", "id,name,ts,rev\n1,apple,old,1\n")
        new = self._write("new.csv", "id,name,ts,rev\n1,apple,new,2\n")
        buf = io.StringIO()
        with patch(
            "sys.argv",
            ["csv-diff", old, new, "--key", "id", "--ignore", "ts", "--ignore", "rev"],
        ):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit as e:
                    exit_code = e.code
        self.assertEqual(exit_code, 0)

    def test_missing_key_column_exits_2(self):
        old = self._write("old.csv", "name\napple\n")
        new = self._write("new.csv", "name\nbanana\n")
        with self.assertRaises(SystemExit) as ctx:
            with patch("sys.argv", ["csv-diff", old, new, "--key", "id"]):
                with patch("sys.stderr", new_callable=io.StringIO):
                    main()
        self.assertEqual(ctx.exception.code, 2)

    def test_missing_file_exits_2(self):
        old = self._write("old.csv", "id,name\n1,apple\n")
        with self.assertRaises(SystemExit) as ctx:
            with patch("sys.argv", ["csv-diff", old, "/no/such/file.csv", "--key", "id"]):
                with patch("sys.stderr", new_callable=io.StringIO):
                    main()
        self.assertEqual(ctx.exception.code, 2)

    def test_json_no_diff(self):
        old = self._write("old.csv", "id,name\n1,apple\n")
        new = self._write("new.csv", "id,name\n1,apple\n")
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "id", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit as e:
                    exit_code = e.code
        self.assertEqual(exit_code, 0)
        result = json.loads(buf.getvalue())
        self.assertFalse(result["summary"]["has_diff"])
        self.assertEqual(result["summary"]["added"], 0)

    def test_empty_old_all_added(self):
        old = self._write("old.csv", "id,name\n")
        new = self._write("new.csv", "id,name\n1,apple\n2,banana\n")
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "id", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit as e:
                    exit_code = e.code
        self.assertEqual(exit_code, 1)
        result = json.loads(buf.getvalue())
        self.assertEqual(result["summary"]["added"], 2)
        self.assertEqual(result["summary"]["removed"], 0)

    def test_empty_new_all_removed(self):
        old = self._write("old.csv", "id,name\n1,apple\n2,banana\n")
        new = self._write("new.csv", "id,name\n")
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "id", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit as e:
                    exit_code = e.code
        self.assertEqual(exit_code, 1)
        result = json.loads(buf.getvalue())
        self.assertEqual(result["summary"]["removed"], 2)
        self.assertEqual(result["summary"]["added"], 0)

    def test_real_world_prices_change(self):
        old = self._write(
            "old.csv",
            "sku,name,price,qty\n"
            "A001,apple,1.00,50\n"
            "A002,banana,0.50,100\n"
            "A003,cherry,3.00,20\n",
        )
        new = self._write(
            "new.csv",
            "sku,name,price,qty\n"
            "A001,apple,1.25,50\n"  # price changed
            "A002,banana,0.50,80\n"  # qty changed
            "A004,date,5.00,10\n",  # new row; A003 removed
        )
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "sku", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit:
                    pass
        result = json.loads(buf.getvalue())
        self.assertEqual(result["summary"]["added"], 1)
        self.assertEqual(result["summary"]["removed"], 1)
        self.assertEqual(result["summary"]["modified"], 2)

    def test_non_string_key_values(self):
        old = self._write("old.csv", "id,val\n100,x\n200,y\n")
        new = self._write("new.csv", "id,val\n100,X\n300,z\n")
        buf = io.StringIO()
        with patch("sys.argv", ["csv-diff", old, new, "--key", "id", "--json"]):
            with patch("sys.stdout", buf):
                try:
                    main()
                except SystemExit:
                    pass
        result = json.loads(buf.getvalue())
        self.assertEqual(result["summary"]["modified"], 1)
        self.assertEqual(result["summary"]["removed"], 1)
        self.assertEqual(result["summary"]["added"], 1)


if __name__ == "__main__":
    unittest.main()
