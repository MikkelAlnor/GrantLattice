"""Tests for recurring and rolling deadlines."""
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
import validate

QUARTERS = ["02-01", "05-01", "08-01", "11-01"]


def record(**extra):
    row = {
        "foundation": "Example Foundation", "program": "Visit", "category": "Research stay abroad",
        "deadline": None, "deadline_note": "Note.", "amount_text": "DKK 5,000", "amount_max_dkk": 5000,
        "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
        "research_field": "Biochemistry", "description": "Text.", "link": "https://example.org/",
        "source_verified": True,
    }
    row.update(extra)
    return row


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "state").mkdir()
        shutil.copy(ROOT / "template.html", self.root)

    def errors(self, **extra):
        (self.root / "data" / "a.json").write_text(json.dumps([record(**extra)]), encoding="utf-8")
        return validate.validate(self.root)[0]

    def load(self, today, **extra):
        (self.root / "data" / "a.json").write_text(json.dumps([record(**extra)]), encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", today):
            return build.load()[0]

    # validation
    def test_old_records_and_valid_schedules_pass(self):
        self.assertEqual(self.errors(), [])
        self.assertEqual(self.errors(deadline_type="recurring", recurrence=QUARTERS + ["02-29"]), [])
        self.assertEqual(self.errors(deadline_type="rolling", lead_time_days=60), [])
        self.assertEqual(self.errors(deadline_type="per-event"), [])

    def test_bad_schedule_values_are_errors(self):
        for extra in ({"deadline_type": "weekly"}, {"deadline_type": "recurring"},
                      {"deadline_type": "recurring", "recurrence": []},
                      {"deadline_type": "recurring", "recurrence": ["13-01"]},
                      {"recurrence": ["02-30"]}, {"recurrence": "02-01"}, {"recurrence": ["2-1"]},
                      {"lead_time_days": "60"}, {"lead_time_days": 6.5}, {"lead_time_days": 0},
                      {"lead_time_days": True}):
            self.assertTrue(self.errors(**extra), extra)

    # computation
    def test_next_occurrence(self):
        n = build.next_occurrence
        self.assertEqual(n(QUARTERS, date(2026, 12, 25)), "2027-02-01")  # year wrap
        self.assertEqual(n(QUARTERS, date(2027, 5, 1)), "2027-05-01")  # today exactly
        self.assertEqual(n(QUARTERS, date(2027, 5, 2)), "2027-08-01")
        self.assertEqual(n(["02-29"], date(2027, 1, 1)), "2027-02-28")
        self.assertEqual(n(["02-29"], date(2028, 1, 1)), "2028-02-29")
        self.assertIsNone(n(["bad"], date(2027, 1, 1)))
        self.assertIsNone(n(None, date(2027, 1, 1)))

    def test_load_computes_recurring_and_keeps_explicit_deadline(self):
        r = self.load(date(2026, 12, 25), deadline_type="recurring", recurrence=QUARTERS)
        self.assertEqual((r["deadline"], r["deadline_computed"]), ("2027-02-01", True))
        r = self.load(date(2026, 12, 25), deadline_type="recurring", recurrence=QUARTERS, deadline="2027-03-15")
        self.assertEqual(r["deadline"], "2027-03-15")
        self.assertNotIn("deadline_computed", r)
        r = self.load(date(2026, 12, 25), deadline_type="recurring", recurrence=QUARTERS, deadline="2026-01-01")
        self.assertEqual(r["deadline"], "2027-02-01")  # an old explicit date is replaced

    def test_rolling_and_per_event_text(self):
        r = self.load(date(2027, 1, 1), deadline_type="rolling", lead_time_days=60)
        self.assertIsNone(r["deadline"])
        self.assertEqual(r["deadline_rule"], "Rolling · apply at least 60 days before departure")
        self.assertEqual(self.load(date(2027, 1, 1), deadline_type="rolling")["deadline_rule"], "Rolling · apply any time")
        self.assertIn("own deadline", self.load(date(2027, 1, 1), deadline_type="per-event")["deadline_rule"])
        self.assertNotIn("deadline_rule", self.load(date(2027, 1, 1)))

    # report
    def run_report(self, today, rows):
        (self.root / "data" / "a.json").write_text(json.dumps(rows), encoding="utf-8")
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        class Today(date):
            @classmethod
            def today(cls): return today
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", today), \
                patch.object(report, "ROOT", self.root), patch.object(report, "date", Today), \
                patch.object(report, "SNAP", self.root / "state" / "snapshot.json"), \
                patch.object(report, "NOTICE_DAYS", 60), contextlib.redirect_stdout(out):
            report.main()
        return out.getvalue()

    def section(self, text, title):
        part = text.split("## " + title, 1)[1].split("\n## ", 1)[0]
        return part

    def test_report_ignores_recurring_rollover_but_reports_schedule_change(self):
        row = record(deadline_type="recurring", recurrence=QUARTERS)
        first = self.run_report(date(2027, 1, 10), [row])
        self.assertIn("Deadlines within 60 days (1)", first)  # 1 Feb counts
        later = self.run_report(date(2027, 2, 10), [row])  # computed date rolled to 1 May
        self.assertIn("New or changed deadlines (0)", later)
        self.assertIn("Deadline removed (0)", later)
        changed = self.run_report(date(2027, 2, 11), [record(deadline_type="recurring", recurrence=["03-01"])])
        self.assertIn("New or changed deadlines (1)", changed)

    def test_old_snapshot_formats_still_work(self):
        row = record(deadline_type="recurring", recurrence=QUARTERS)
        k = report.key(row)
        snap = self.root / "state" / "snapshot.json"
        for old in ({k: "2027-02-01"}, {k: {"deadline": "2027-02-01", "foundation": "Example Foundation",
                                              "program": "Visit", "category": "Research stay abroad", "link": ""}}):
            snap.write_text(json.dumps(old), encoding="utf-8")
            shutil.rmtree(self.root / "state" / "history", ignore_errors=True)  # A legacy install has no history.
            out = self.run_report(date(2027, 1, 10), [row])
            self.assertIn("## New or changed deadlines (", out)

    def test_build_output_and_template_badges(self):
        (self.root / "data" / "a.json").write_text(json.dumps([
            record(deadline_type="recurring", recurrence=QUARTERS),
            record(program="Rolling", deadline_type="rolling", lead_time_days=60)]), encoding="utf-8")
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", date(2026, 12, 25)), \
                contextlib.redirect_stdout(io.StringIO()):
            build.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('"deadline_computed": true', html)
        self.assertIn('class="b-rec"', html)
        self.assertIn("Every year: ", html)
        self.assertIn(">rolling</span>", html)
        self.assertIn("r.deadline_rule", html)
        csv_text = (self.root / "grants.csv").read_text(encoding="utf-8-sig")
        self.assertIn("deadline_rule", csv_text)
        self.assertIn("2027-02-01", csv_text)


if __name__ == "__main__":
    unittest.main()
