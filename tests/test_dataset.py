import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

import _paths  # noqa: F401
import dataset

CSV = 'month,region,revenue,is_new\n2026-01-01,EMEA,10.5,true\n2026-02-01,"A, B",20,false\n'


class WriteTests(unittest.TestCase):
    def setUp(self):
        self.project = Path(tempfile.mkdtemp())

    def test_files_and_manifest(self):
        entry = dataset.write_dataset(self.project, "rev", "select 1", CSV, 1000, backend="mcp")
        self.assertEqual(entry["rows"], 2)
        self.assertFalse(entry["truncated"])
        self.assertEqual(
            [c["type"] for c in entry["columns"]], ["date", "string", "number", "boolean"]
        )
        self.assertEqual((self.project / "queries" / "rev.sql").read_text(), "select 1\n")
        manifest = json.loads((self.project / "data" / "manifest.json").read_text())
        self.assertEqual(manifest["datasets"]["rev"]["csv_file"], "data/rev.csv")
        self.assertEqual(dataset.parse_csv((self.project / "data" / "rev.csv").read_text())[1][1][1], "A, B")

    def test_result_as_long_as_its_limit_is_marked_truncated(self):
        entry = dataset.write_dataset(self.project, "rev", "select 1", CSV, 2, backend="mcp")
        self.assertTrue(entry["truncated"])

    def test_second_dataset_keeps_the_first(self):
        dataset.write_dataset(self.project, "a", "select 1", CSV, 1000, backend="mcp")
        dataset.write_dataset(self.project, "b", "select 2", CSV, 1000, backend="mcp")
        self.assertEqual(sorted(dataset.load_manifest(self.project)["datasets"]), ["a", "b"])

    def test_profile(self):
        dataset.write_dataset(self.project, "rev", "select 1", CSV, 1000, backend="mcp")
        profile = dataset.profile_dataset(self.project, "rev")
        revenue = next(c for c in profile["columns"] if c["name"] == "revenue")
        self.assertEqual((revenue["min"], revenue["max"], revenue["distinct"]), (10.5, 20.0, 2))

    def test_ragged_csv_is_rejected(self):
        with self.assertRaises(dataset.DatasetError):
            dataset.parse_csv("a,b\n1\n")


class NameTests(unittest.TestCase):
    def test_names_cannot_leave_the_project(self):
        for name in ("../x", "a/b", "A", "", ".hidden", "x" * 65):
            with self.subTest(name=name), self.assertRaises(dataset.DatasetError):
                dataset.validate_name(name)
        self.assertEqual(dataset.validate_name("revenue_by-month1"), "revenue_by-month1")


class TypeTests(unittest.TestCase):
    def test_types(self):
        self.assertEqual(dataset.infer_type(["1", "-2", ""]), "integer")
        self.assertEqual(dataset.infer_type(["1.5", "2", "1e3"]), "number")
        self.assertEqual(dataset.infer_type(["true", "FALSE"]), "boolean")
        self.assertEqual(dataset.infer_type(["2026-01-31"]), "date")
        self.assertEqual(dataset.infer_type(["2026-01-31 10:00:00", "2026-01-31T10:00:00Z"]), "datetime")
        self.assertEqual(dataset.infer_type(["a", "1"]), "string")
        self.assertEqual(dataset.infer_type(["", ""]), "string")


class AgentReplyTests(unittest.TestCase):
    def test_csv_block_is_extracted(self):
        reply = "Here you go\n```csv\na,b\n1,2\n```\n"
        self.assertEqual(dataset.extract_csv(["earlier", reply]), "a,b\n1,2\n")

    def test_query_error_is_reported(self):
        with self.assertRaises(dataset.DatasetError) as raised:
            dataset.extract_csv(["QUERY_ERROR: table not found"])
        self.assertIn("table not found", str(raised.exception))

    def test_reply_without_csv(self):
        with self.assertRaises(dataset.DatasetError) as raised:
            dataset.extract_csv(["I could not run that."])
        self.assertEqual(raised.exception.exit_code, dataset.EXIT_NO_CSV)

    def test_fetch_refuses_a_write_before_any_network_call(self):
        project = tempfile.mkdtemp()
        with contextlib.redirect_stdout(io.StringIO()):
            code = dataset.main(["--dir", project, "fetch", "--name", "x", "--sql", "drop table t"])
        self.assertEqual(code, dataset.EXIT_BLOCKED)
        self.assertFalse((Path(project) / "data").exists())


if __name__ == "__main__":
    unittest.main()
