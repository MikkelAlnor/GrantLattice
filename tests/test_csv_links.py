"""Tests for CSV formula-injection protection and check_links data handling."""
import contextlib
import csv
import io
import json
import shutil
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import check_links


class CsvSafeTests(unittest.TestCase):
    def test_helper(self):
        for v in ("=1+1", "+1", "-1", "@cmd", "\tx", "\rx"):
            self.assertEqual(build.csv_safe(v), "'" + v)
        for v in ("2027-01-15", "Plain text", "", 5000, 5000.0, None, "a=b"):
            self.assertEqual(build.csv_safe(v), v)

    def test_grants_csv_is_prefixed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            shutil.copy(ROOT / "template.html", root)
            (root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
            # A valid listing (build.py refuses data that validate.py rejects) with hostile text cells.
            row = {"foundation": '=HYPERLINK("http://x","y")', "program": "P", "category": "Research stay abroad",
                   "deadline": "2027-01-15", "deadline_note": "Fixed date.", "amount_text": "DKK 5,000",
                   "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan", "eligibility": "@cmd",
                   "research_field": "Biochemistry", "description": "+1", "link": "https://example.org/",
                   "source_verified": True}
            (root / "data" / "a.json").write_text(json.dumps([row]), encoding="utf-8")
            with patch.object(build, "ROOT", root), patch.object(build, "TODAY", date(2027, 1, 1)):
                with contextlib.redirect_stdout(io.StringIO()):
                    build.main()
            with (root / "grants.csv").open(encoding="utf-8-sig") as fh:
                out = list(csv.DictReader(fh, delimiter=";"))
        self.assertEqual(out[0]["foundation"], "'" + row["foundation"])
        self.assertEqual(out[0]["description"], "'+1")
        self.assertEqual(out[0]["eligibility"], "'@cmd")
        self.assertEqual(out[0]["deadline"], "2027-01-15")
        self.assertEqual(out[0]["amount_max_dkk"], "5000")  # a whole number has no ".0"

    def test_template_helper_and_columns(self):
        html = (ROOT / "template.html").read_text(encoding="utf-8")
        self.assertIn('const cs=v=>typeof v==="string"&&/^(?:[\\t\\r]|\\s*[=+\\-@])/.test(v)?"\'"+v:v', html)
        self.assertIn("String(cs(v)??", html)
        for field in ("deadline_note", "research_field", "description", "region"):
            self.assertIn(f'"{field}"', html.split('$("#csv").onclick', 1)[1].split("\n", 1)[0])


class CheckLinksDataTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()

    def write(self, name, text):
        (self.root / "data" / name).write_text(text, encoding="utf-8")

    def test_skips_bad_files_and_entries(self):
        self.write("a_bad.json", "{not json")
        self.write("b_dict.json", '{"link": "https://x.org"}')
        self.write("c_nan.json", '[{"link": NaN}]')
        self.write("d_ok.json", json.dumps(["text", 3, None, {"link": "https://ok.org/"}, {"program": "no link"}]))
        err = io.StringIO()
        with patch.object(check_links, "ROOT", self.root), contextlib.redirect_stderr(err):
            found = list(check_links.listings())
        self.assertEqual([(f, r["link"]) for f, r in found], [("d_ok.json", "https://ok.org/")])
        text = err.getvalue()
        self.assertIn("WARNING: data/a_bad.json could not be read; its links were not checked. "
                      "Run python3 validate.py for details.", text)
        self.assertIn("b_dict.json", text)
        self.assertIn("c_nan.json", text)
        self.assertNotIn("d_ok.json", text)

    def test_no_data_message(self):
        out = io.StringIO()
        with patch.object(check_links, "ROOT", self.root), contextlib.redirect_stdout(out):
            code = check_links.main([])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().strip(), "No listings yet. Nothing to check.")

    def test_unreadable_file_does_not_crash_main(self):
        self.write("a.json", "oops")
        out = io.StringIO()
        with patch.object(check_links, "ROOT", self.root), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            code = check_links.main([])
        self.assertEqual(code, 0)
        self.assertIn("Checked 0 links", out.getvalue())


if __name__ == "__main__":
    unittest.main()
