"""Check the durable shortlist: marks file in the build, the report section and the dashboard controls."""
import contextlib
from datetime import date, timedelta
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


def marks_file(**entries):
    return {"version": 1, "exported": "2027-01-01", "marks": entries}


class ShortlistTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "state").mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        self.today = date(2027, 1, 1)

    def record(self, program="Research visit", deadline="2999-01-15"):
        return {"foundation": "Example Foundation", "program": program, "category": "Research stay abroad",
                "deadline": deadline, "deadline_note": "Fixed date.", "amount_text": "Up to DKK 5,000.", "amount_max_dkk": 5000,
                "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
                "research_field": "Biochemistry", "description": "Supports visits.", "link": "https://example.org/",
                "source_verified": True}

    def write_data(self, rows):
        (self.root / "data" / "example.json").write_text(json.dumps(rows), encoding="utf-8")

    def run_build(self):
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today):
            with contextlib.redirect_stdout(out):
                build.main()
        return out.getvalue(), (self.root / "dashboard.html").read_text(encoding="utf-8")

    def run_report(self):
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", self.root / "state" / "snapshot.json"):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        return (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")

    def write_marks(self, data):
        (self.root / "state" / "marks.json").write_text(json.dumps(data), encoding="utf-8")

    def test_build_puts_valid_marks_into_meta(self):
        self.write_data([self.record()])
        key = report.key(self.record())
        self.write_marks(marks_file(**{key: {"mark": "interested", "note": "Ask <b>Eva</b>", "updated": "2027-01-01"}}))
        out, html = self.run_build()
        self.assertNotIn("WARNING", out)
        self.assertIn('"saved_marks"', html)
        self.assertIn("Ask \\u003cb\\u003eEva", html)

    def test_build_ignores_invalid_marks_with_a_warning(self):
        self.write_data([self.record()])
        for bad in ('not json', json.dumps({"version": 2, "marks": {}}), json.dumps({"version": 1, "marks": []}),
                    json.dumps(marks_file(x={"mark": "maybe", "note": "", "updated": "2027-01-01"}))):
            (self.root / "state" / "marks.json").write_text(bad, encoding="utf-8")
            out, html = self.run_build()
            self.assertIn("WARNING: state/marks.json", out)
            self.assertNotIn('"saved_marks"', html)

    def test_build_without_marks_file_is_silent(self):
        self.write_data([self.record()])
        out, html = self.run_build()
        self.assertNotIn("WARNING", out)
        self.assertNotIn('"saved_marks"', html)

    def test_report_lists_shortlist_with_note(self):
        a, b, c = self.record("A", "2999-05-01"), self.record("B", "2999-06-01"), self.record("C", "2999-07-01")
        self.write_data([a, b, c])
        self.write_marks(marks_file(**{
            report.key(a): {"mark": "interested", "note": "line one\nline two", "updated": "2027-01-01"},
            report.key(b): {"mark": "applied", "note": "", "updated": "2027-01-01"},
            report.key(c): {"mark": "skip", "note": "", "updated": "2027-01-01"}}))
        text = self.run_report()
        self.assertIn("## Your shortlist (2)", text)
        section = text.split("## Your shortlist (2)")[1].split("\n## ")[0]
        self.assertIn("Example Foundation – A", section)
        self.assertIn("· Interested · Note: line one line two", section)
        self.assertIn("Example Foundation – B", section)
        self.assertIn("· Applied", section)
        self.assertNotIn("– C", section)
        self.assertLess(text.index("## Your shortlist"), text.index("## Deadlines within"))

    def test_report_without_marks_has_no_shortlist(self):
        self.write_data([self.record("A", "2999-05-01")])
        self.assertNotIn("Your shortlist", self.run_report())

    def test_report_warns_about_removed_and_changed_marked_listings(self):
        kept, gone = self.record("Kept", "2999-05-01"), self.record("Gone", "2999-06-01")
        self.write_data([kept])
        self.write_marks(marks_file(**{
            report.key(kept): {"mark": "interested", "note": "", "updated": "2027-01-01"},
            report.key(gone): {"mark": "interested", "note": "", "updated": "2027-01-01"}}))
        (self.root / "state" / "snapshot.json").write_text(json.dumps({
            report.key(kept): {"deadline": "2999-04-01", "foundation": "Example Foundation", "program": "Kept",
                               "category": "Research stay abroad", "link": ""},
            report.key(gone): {"deadline": "2999-06-01", "foundation": "Example Foundation", "program": "Gone",
                               "category": "Research stay abroad", "link": ""}}), encoding="utf-8")
        text = self.run_report()
        self.assertIn("⚠ Removed: Example Foundation – Gone (you marked it Interested)", text)
        self.assertIn("⚠ Deadline changed: Example Foundation – Kept: 2999-04-01 → 2999-05-01 (you marked it Interested)", text)
        self.assertIn("## Your shortlist (1)", text)

    def test_template_has_notes_and_export_import_controls(self):
        html = (ROOT / "template.html").read_text(encoding="utf-8")
        for needle in ('id="mkSave"', 'id="mkLoad"', 'accept=".json,application/json"', "grantlattice-marks.json",
                       "state/marks.json", "META.saved_marks", "data-note=", "My notes", "📝", "version:1"):
            self.assertIn(needle, html)
        self.assertNotIn("saved only in this browser", html.lower())

    def test_template_reminds_about_unsaved_marks(self):
        html = (ROOT / "template.html").read_text(encoding="utf-8")
        for needle in ('id="mkRem"', 'id="mkRemLater"', "MK_REMIND=3", "grantlattice-marks-saved",
                       "not saved to a file yet"):
            self.assertIn(needle, html)


if __name__ == "__main__":
    unittest.main()
