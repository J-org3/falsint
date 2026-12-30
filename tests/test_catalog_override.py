from contextlib import redirect_stdout, redirect_stderr
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest

from falsint.cli import main


class OverrideTests(unittest.TestCase):
    def test_local_catalog_replaces_built_in_for_one_invocation(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "catalog.csv"
            path.write_text("tool,site,merged_on,pr,note\n"
                            "maigret,OpenSea,2026-11-13,3371,Synthetic catalog example\n",
                            encoding="utf-8")
            fixture = Path(__file__).resolve().parents[1] / "examples" / "maigret.json"
            args = ["audit", str(fixture), "--json"]
            for extra, expected in ((["--catalog", str(path)], 1), ([], 2)):
                out = StringIO()
                with redirect_stdout(out):
                    self.assertEqual(main(args + extra), 0)
                data = json.loads(out.getvalue())
                self.assertEqual(data["summary"]["needs_review"], expected)

    def test_malformed_catalog(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "catalog.csv"
            path.write_text("wrong,header\n", encoding="utf-8")
            errors = StringIO()
            with redirect_stderr(errors):
                self.assertEqual(main(["catalog", "--catalog", str(path)]), 2)
            self.assertIn("invalid catalog", errors.getvalue())
