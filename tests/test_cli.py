from contextlib import redirect_stdout, redirect_stderr
import csv
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from falsint.cli import main
from falsint.readers import parse


EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ReaderTests(unittest.TestCase):
    def test_bad_json(self):
        for text in ("{", "[]", '{"a":[]}', '{"a":{},"a":{}}',
                     '{"a":{"status":"Claimed","sitename":"b"}}',
                     '{"a":{"status":{}}}', '{"a":{"status":"Claimed","http_status":-1}}',
                     '{"a\\u001b[0m":{"status":"unknown"}}'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                list(parse(text, ".json", "S1"))

    def test_bad_csv(self):
        head = "name,url_user,exists,http_status,response_time_s"
        for text in (head + ",error_reason", "name,url_user,exists,http_status",
                     head + ",name", head + "\na,x,Claimed",
                     head + "\na,https://example.org,Claimed,200,1,extra"):
            with self.subTest(text=text), self.assertRaises(ValueError):
                list(parse(text, ".csv", "S1"))

    def test_jsonl_line_numbers(self):
        line = '{"sitename":"X","status":{"status":"Unknown"},"http_status":0}'
        rows = list(parse(line + "\n\n" + line, ".jsonl", "S4"))
        self.assertEqual([x.record for x in rows], [1, 3])
        self.assertIsNone(rows[1].http)

    def test_csv_bom_and_unrecognized_status(self):
        rows = list(parse("\ufeffname,url_user,exists,http_status,error_reason\n"
                          '"A, B",https://example.org,unexpected,200,', ".CSV", "S1"))
        self.assertEqual((rows[0].tool, rows[0].site, rows[0].outcome), ("maigret", "A, B", "unknown"))


class CliTests(unittest.TestCase):
    def call(self, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            code = main(list(map(str, args)))
        return code, stdout.getvalue(), stderr.getvalue()

    def test_demo_has_no_network_or_handles(self):
        with patch("socket.socket", side_effect=AssertionError("network access")):
            code, out, err = self.call("demo", "--json")
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("case-alpha", out)
        self.assertNotIn("news.example", out)
        result = json.loads(out)
        self.assertTrue(result["demo"])
        self.assertEqual(result["summary"]["records"], 7)
        self.assertEqual(result["summary"]["groups"], 5)
        self.assertEqual(result["summary"]["needs_review"], 4)

    def test_demo_text(self):
        code, out, err = self.call("demo", "--fail-on-review")
        self.assertEqual((code, err), (1, ""))
        self.assertIn("CONFLICT", out)
        self.assertIn("S1:1", out)
        self.assertIn("S2:1", out)
        self.assertIn("github.com/soxoj/maigret/pull/3371", out)

    def test_catalog(self):
        code, out, err = self.call("catalog", "--all")
        self.assertEqual((code, err), (0, ""))
        self.assertEqual(out.count("https://github.com/"), 50)

    def test_first_party_formats(self):
        code, out, err = self.call("audit", EXAMPLES / "sherlock.csv", EXAMPLES / "maigret.json",
                                   EXAMPLES / "maigret.csv", "--json", "--captured-on", "2026-11-01")
        self.assertEqual((code, err), (0, ""))
        result = json.loads(out)
        self.assertFalse(result["demo"])
        self.assertEqual(result["captured_on"], "2026-11-01")
        summary = result["summary"]
        self.assertEqual(summary["records"], 6)
        self.assertEqual(summary["groups"], 4)
        self.assertEqual(summary["states"]["not_claimed"], 1)
        self.assertEqual(summary["needs_review"], 3)

    def test_output_protection(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "review.json"
            self.assertEqual(self.call("demo", "-o", out)[0], 0)
            original = out.read_bytes()
            self.assertTrue(json.loads(original)["demo"])
            self.assertEqual(self.call("demo", "-o", out)[0], 2)
            self.assertEqual(out.read_bytes(), original)
            target = Path(folder) / "review.csv"
            self.assertEqual(self.call("demo", "-o", target)[0], 0)
            self.assertEqual(len(list(csv.DictReader(StringIO(target.read_text())))), 7)

    def test_invalid_file_prevents_partial_report(self):
        with tempfile.TemporaryDirectory() as folder:
            bad = Path(folder) / "broken.ndjson"
            bad.write_text('{"sitename":"Site","status":"Claimed"}\n{', encoding="utf-8")
            output = bad.with_suffix(".json")
            code, out, err = self.call("audit", EXAMPLES / "sherlock.csv", bad, "-o", output)
            self.assertEqual((code, out), (2, ""))
            self.assertIn("S2", err)
            self.assertIn("line 2", err)
            self.assertFalse(output.exists())

    def test_empty_export(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "empty.json"
            path.write_text("{}", encoding="utf-8")
            code, out, err = self.call("audit", path, "--fail-on-review")
            self.assertEqual((code, err), (0, ""))
            self.assertIn("No observations", out)

    def test_missing_file(self):
        code, out, err = self.call("audit", EXAMPLES / "absent.csv")
        self.assertEqual((code, out), (2, ""))
        self.assertIn("S1", err)
