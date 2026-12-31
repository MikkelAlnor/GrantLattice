"""Check that build.py and report.py cope with bad data and damaged state files."""
import contextlib
from datetime import date
import io
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import report


class HardeningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "state").mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        self.today = date(2027, 1, 1)

    def record(self, **changes):
        row = {
            "foundation": "Example Foundation", "program": "Research visit",
            "category": "Research stay abroad", "deadline": "2027-01-15",
            "deadline_note": "Apply early.", "amount_text": "Up to DKK 5,000.",
            "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan",
            "eligibility": "PhD students", "research_field": "Biochemistry",
            "description": "Supports visits.", "link": "https://example.org/",
            "source_verified": True,
        }
        row.update(changes)
        return row

    def write(self, name, rows):
        (self.root / "data" / name).write_text(json.dumps(rows), encoding="utf-8")

    def run_in_root(self, func):
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today), \
                patch.object(report, "ROOT", self.root), patch.object(report, "SNAP", self.root / "state" / "snapshot.json"), \
                contextlib.redirect_stdout(out):
            result = func()
        return result, out.getvalue()

    def test_load_survives_bad_date_and_null_names(self):
        self.write("a.json", [self.record(deadline="2027-02-30"),
                              self.record(foundation=None, program=None, deadline="2027-03-01")])
        rows, _ = self.run_in_root(build.load)
        self.assertEqual(len(rows), 2)
        self.assertTrue(all(r["deadline"] is None or r["deadline"] == "2027-03-01" for r in rows))
        self.assertIn("listed as 2027-02-30", [r for r in rows if r["foundation"]][0]["deadline_note"])

    def test_load_warns_about_duplicates_and_names_both_files(self):
        self.write("a.json", [self.record()])
        self.write("b.json", [self.record(foundation="EXAMPLE foundation")])
        rows, out = self.run_in_root(build.load)
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["source_file"], "a")
        self.assertIn("is in both data/a.json and data/b.json. The copy in data/b.json is left out.", out)
        self.assertNotIn("appears twice", out)

    def test_load_warns_about_unreadable_json(self):
        (self.root / "data" / "bad.json").write_text("{nope", encoding="utf-8")
        rows, out = self.run_in_root(build.load)
        self.assertEqual(rows, [])
        self.assertIn("WARNING: data/bad.json could not be read", out)
        self.assertIn("python3 validate.py", out)

    def test_build_refuses_on_validation_errors(self):
        self.write("a.json", [self.record(deadline="2027-02-30")])
        with self.assertRaises(SystemExit) as ctx:
            self.run_in_root(build.main)
        self.assertEqual(ctx.exception.code, 1)
        self.assertFalse((self.root / "dashboard.html").exists())

    def test_build_message_for_null_foundation(self):
        self.write("a.json", [self.record(foundation=None)])
        out = io.StringIO()
        with self.assertRaises(SystemExit), contextlib.redirect_stdout(out):
            with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today):
                build.main()
        self.assertIn(f"Fix the data, then run {build.PYTHON_CMD} build.py again.", out.getvalue())

    def test_build_survives_damaged_state_files(self):
        self.write("a.json", [self.record()])
        for name in ("last_scan.json", "added.json"):
            (self.root / "state" / name).write_text("{broken", encoding="utf-8")
        _, out = self.run_in_root(build.main)
        self.assertTrue((self.root / "dashboard.html").exists())
        self.assertIn("state/last_scan.json is damaged", out)
        backup = self.root / "state" / "added.json.corrupt-20270101"
        self.assertEqual(backup.read_text(encoding="utf-8"), "{broken")
        added = json.loads((self.root / "state" / "added.json").read_text(encoding="utf-8"))
        self.assertEqual(list(added.values()), ["2027-01-01"])

    def test_report_treats_damaged_snapshot_as_first_scan(self):
        self.write("a.json", [self.record()])
        (self.root / "state" / "snapshot.json").write_text("[oops", encoding="utf-8")
        with patch.object(sys, "argv", ["report.py"]):
            _, out = self.run_in_root(report.main)
        self.assertIn("state/snapshot.json is damaged", out)
        self.assertIn("First scan", out)

    def test_scripts_have_a_python_version_guard(self):
        for name in ("build.py", "report.py", "validate.py", "check_links.py", "retry_scan.py"):
            text = (ROOT / name).read_text(encoding="utf-8")
            guard = text.index("sys.version_info < (3, 9)")
            self.assertIn("GrantLattice needs Python 3.9 or newer", text, name)
            first_import = min(i for i in (text.find("\nimport csv"), text.find("\nimport argparse"),
                                           text.find("\nimport concurrent"), text.find("\nimport json"))
                               if i >= 0)
            self.assertLess(guard, first_import, name)


if __name__ == "__main__":
    unittest.main()
