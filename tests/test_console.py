"""Interactive console behavior, including fallback on noninteractive streams."""

import json
import os
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from falsint.audit import Catalog
from falsint.banner import banner
from falsint.cli import arguments, main
from falsint.console import Console, split_command

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class ConsoleTests(unittest.TestCase):
    def transcript(self, commands, *options):
        output = StringIO()
        with patch("sys.stdin", StringIO(commands)), redirect_stdout(output):
            self.assertEqual(main(["console", *options]), 0)
        return output.getvalue()

    def test_interactive_default(self):
        with patch("sys.stdin.isatty", return_value=True), patch("sys.stdout.isatty", return_value=True):
            self.assertEqual(arguments([]).command, "console")
            self.assertEqual(arguments(["demo"]).command, "demo")

    def test_banner_color_and_width(self):
        catalog = Catalog()
        for width in [36, 40, 78, 79, 80, 120]:
            text = banner(catalog, False, width)
            self.assertTrue(text.isascii())
            self.assertNotIn("\033", text)
            self.assertIn("50 historical advisories", text)
            self.assertLessEqual(max(map(len, text.splitlines())), width)
        red = banner(catalog, True, 80)
        self.assertIn("\033[1;91m", red)
        self.assertIn("\033[1;97mX", red)

    def test_no_color(self):
        with patch("falsint.console.terminal_supports_ansi", return_value=True):
            with patch.dict(os.environ, {"NO_COLOR": "1"}):
                self.assertNotIn("\033", self.transcript("demo\nexit\n"))
            self.assertNotIn("\033", self.transcript("banner\nquit\n", "--no-color"))

    def test_demo_drill_down(self):
        with patch("socket.socket", side_effect=AssertionError("network not allowed")):
            out = self.transcript("demo\nshow F0001\nshow all\nback\nshow\nexit\n")
        self.assertIn("Review queue 4", out)
        self.assertIn("pull/3081", out)
        self.assertIn("S2:1", out)
        self.assertIn("UNLISTED", out)
        self.assertIn("No results loaded", out)
        self.assertNotIn("case-alpha", out)

    def test_quoted_path_parsing(self):
        self.assertEqual(split_command(r'audit "C:\Test Files\a.csv" b#2.json'),
                         ["audit", r"C:\Test Files\a.csv", "b#2.json"])

    def test_workspace_export_and_overwrite_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "case folder.csv"
            source.write_bytes((EXAMPLES / "sherlock.csv").read_bytes())
            dest = Path(tmp) / "result.json"
            text = self.transcript(f'''use audit
set inputs "{source}" "{EXAMPLES / "maigret.json"}"
set date 2026-11-01
show options
run
export "{dest}"
demo
export "{dest}"
exit
''')
            self.assertIn("Output already exists", text)
            report = json.loads(dest.read_text(encoding="utf-8"))
            self.assertEqual(report["captured_on"], "2026-11-01")
            self.assertEqual(report["summary"]["records"], 4)
            self.assertFalse(report["demo"])

    def test_changed_options_clear_results(self):
        text = self.transcript(f'audit "{EXAMPLES / "maigret.json"}"\nset date 2025-01-01\nshow\n'
                               'run\nunset date\nshow all\nrun\nshow options\n')
        self.assertEqual(text.count("No results loaded"), 2)
        self.assertIn("Capture     unknown", text)

    def test_errors_are_recoverable(self):
        text = self.transcript('use audit\nrun\nset date bad\naudit "bad quote\naudit missing.csv\n'
                               'show F0001\nnot-a-command\nhelp\nuse demo\nrun\nshow F9999\n')
        self.assertIn("No inputs", text)
        self.assertIn("No closing quotation", text)
        self.assertIn("existing local file", text)
        self.assertIn("Unknown command", text)
        self.assertIn("Review queue 4", text)
        self.assertIn("Unknown group", text)

    def test_keyboard_interrupt_and_eof(self):
        output = StringIO()
        with patch("builtins.input", side_effect=[KeyboardInterrupt(), "demo", EOFError()]), \
                redirect_stdout(output), patch("sys.stdin", StringIO()):
            self.assertEqual(Console(Catalog()).loop(), 0)
        self.assertIn("Cancelled", output.getvalue())
        self.assertIn("Review queue 4", output.getvalue())

    def test_custom_catalog(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "custom.csv"
            path.write_text("tool,site,merged_on,pr,note\nsherlock,Example,2026-10-12,7,Test\n")
            text = self.transcript("catalog all\ndemo\n", "--catalog", str(path))
            self.assertIn("sherlock-project/sherlock/pull/7", text)
            self.assertIn("Review queue 2", text)
