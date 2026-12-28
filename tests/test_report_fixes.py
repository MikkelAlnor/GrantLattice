"""Check report.py: recurring deadlines, hidden listings, totals and same-day reports."""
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


class ReportFixTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for d in ("data", "state"):
            (self.root / d).mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n- **Destinations:** Europe\n", encoding="utf-8")
        self.snap = self.root / "state" / "snapshot.json"
        self.today = date.today()

    def record(self, program, deadline=None, destination="Denmark", **extra):
        r = {"foundation": "Example Foundation", "program": program, "category": "Research stay abroad",
             "deadline": deadline, "deadline_note": "Apply before departure.", "amount_text": "Up to DKK 5,000.",
             "amount_max_dkk": 5000, "duration": "1 month", "destination": destination,
             "eligibility": "PhD students", "research_field": "Biochemistry", "description": "Supports visits.",
             "link": "https://example.org/", "source_verified": True}
        r.update(extra)
        return r

    def run_report(self, rows, snapshot=None, args=()):
        (self.root / "data" / "example.json").write_text(json.dumps(rows), encoding="utf-8")
        if snapshot is not None:
            # An explicit snapshot acts as a legacy install: no state/history/ folder.
            shutil.rmtree(self.root / "state" / "history", ignore_errors=True)
            self.snap.write_text(json.dumps(snapshot), encoding="utf-8")
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root), \
                patch.object(report, "SNAP", self.snap), patch.object(sys, "argv", ["report.py", *args]):
            with contextlib.redirect_stdout(out):
                report.main(args)
        return out.getvalue()

    def recurring(self, stale):
        rec = [(self.today + timedelta(days=40)).strftime("%m-%d"), (self.today + timedelta(days=200)).strftime("%m-%d")]
        row = self.record("Recurring", stale, deadline_type="recurring", recurrence=rec)
        return row, rec

    def test_recurring_with_stale_deadline_is_not_changed(self):
        row, rec = self.recurring((self.today - timedelta(days=30)).isoformat())
        self.assertEqual(report.schedule({**row}), "recurring:" + ",".join(rec))
        # Scan 1 stored the computed date; scan 2 has a stale past date in the data file.
        nxt = build.next_occurrence(rec, build.TODAY)
        first = {**row, "deadline": nxt}
        with patch.object(build, "ROOT", self.root):
            (self.root / "data" / "example.json").write_text(json.dumps([first]), encoding="utf-8")
            self.run_report([first], {})
            snap = json.loads(self.snap.read_text(encoding="utf-8"))
            self.assertEqual(snap[report.key(row)]["recurrence"], rec)
            # Scan 1 was a week ago.
            hist = self.root / "state" / "history"
            (hist / f"{self.today}.json").replace(hist / f"{self.today - timedelta(days=7)}.json")
            text = self.run_report([row])
        self.assertIn("New or changed deadlines (0)", text)
        self.assertEqual(json.loads((self.root / "state" / "last_scan.json").read_text(encoding="utf-8"))["changed"], {})
        # The data file's stale date is replaced by the next occurrence.
        loaded = [r for r in self.load_rows() if r["program"] == "Recurring"][0]
        self.assertEqual(loaded["deadline"], nxt)
        self.assertTrue(loaded["deadline_computed"])

    def load_rows(self):
        with patch.object(build, "ROOT", self.root):
            return build.load()

    def test_recurring_old_snapshot_without_recurrence_is_not_changed(self):
        row, rec = self.recurring(None)
        nxt = build.next_occurrence(rec, build.TODAY)
        text = self.run_report([{**row, "deadline": nxt}], {report.key(row): nxt})
        self.assertIn("New or changed deadlines (0)", text)

    def test_changed_entry_never_has_equal_dates(self):
        d = (self.today + timedelta(days=20)).isoformat()
        row = self.record("Plain", d)
        text = self.run_report([row], {report.key(row): {"deadline": d, "recurrence": ["01-01"], "foundation": "Example Foundation", "program": "Plain", "category": "Research stay abroad", "link": ""}})
        self.assertIn("New or changed deadlines (0)", text)

    def test_hidden_listings_are_summarised_in_each_section(self):
        d = (self.today + timedelta(days=20)).isoformat()
        shown = self.record("Shown", d)
        h_new = self.record("HiddenNew", d, destination="USA")
        h_chg = self.record("HiddenChanged", d, destination="USA")
        h_lost = self.record("HiddenLost", None, destination="Canada", deadline_type="rolling")
        old = lambda r, dl: {"deadline": dl, "foundation": r["foundation"], "program": r["program"],
                             "category": r["category"], "link": ""}
        snapshot = {report.key(shown): old(shown, d),
                    report.key(h_chg): old(h_chg, (self.today + timedelta(days=5)).isoformat()),
                    report.key(h_lost): old(h_lost, d),
                    "gone|gone": {"deadline": None, "foundation": "Gone", "program": "Gone",
                                  "category": "Postdoc fellowship", "link": ""}}
        text = self.run_report([shown, h_new, h_chg, h_lost], snapshot)
        self.assertIn("Also 1 new listing hidden by your profile (destination: ", text)
        self.assertIn("Also 1 listing with a changed deadline hidden by your profile (destination: ", text)
        self.assertIn("Also 1 listing with a removed deadline hidden by your profile (destination: ", text)
        self.assertIn("Also 1 removed listing hidden by your profile (grant type: Postdoc fellowship: 1)", text)
        self.assertIn("New listings since the last scan (0)", text)
        self.assertNotIn("HiddenNew", text)

    def test_header_counts_shown_and_hidden(self):
        d = (self.today + timedelta(days=20)).isoformat()
        rows = [self.record("A", d), self.record("B", None), self.record("C", d, destination="USA")]
        text = self.run_report(rows, {})
        self.assertIn("2 listings shown · 1 hidden by your profile · 1 with a known deadline", text)
        self.assertNotIn("in total", text)
        (self.root / "state" / "snapshot.json").unlink()
        text = self.run_report(rows)
        self.assertIn("## First scan: 3 listings found", text)
        self.assertIn("2 shown, 1 hidden by your profile.", text)
        text = self.run_report(rows[:2], {})
        self.assertIn("2 listings shown · 1 with a known deadline", text)

    def test_same_day_reports_do_not_overwrite(self):
        rows = [self.record("A", (self.today + timedelta(days=20)).isoformat())]
        paths = []
        for _ in range(3):
            paths.append(self.run_report(rows).strip().rsplit("Report saved: ", 1)[1])
        day = self.today.isoformat()
        self.assertEqual([Path(p).name for p in paths], [f"{day}.md", f"{day}-2.md", f"{day}-3.md"])
        self.assertTrue(all(Path(p).exists() for p in paths))


if __name__ == "__main__":
    unittest.main()
