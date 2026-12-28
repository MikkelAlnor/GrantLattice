"""Check report.py history: state/history/, the baseline rule, same-day re-runs, legacy installs and pruning."""
import contextlib
from datetime import date, timedelta
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import report

DAY1 = date(2027, 1, 4)
DAY2 = date(2027, 1, 11)


def record(program, deadline="2027-06-01"):
    return {"foundation": "Example Foundation", "program": program, "category": "Research stay abroad",
            "deadline": deadline, "deadline_note": "Fixed date.", "amount_text": "Up to DKK 5,000.",
            "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
            "research_field": "Biochemistry", "description": "Supports visits.", "link": "https://example.org/",
            "source_verified": True}


class ReportHistoryTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for d in ("data", "state"):
            (self.root / d).mkdir()
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n", encoding="utf-8")
        self.state = self.root / "state"
        self.hist = self.state / "history"

    def run_report(self, today, rows, args=()):
        (self.root / "data" / "a.json").write_text(json.dumps(rows), encoding="utf-8")

        class Today(date):
            @classmethod
            def today(cls): return today
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", today), \
                patch.object(report, "ROOT", self.root), patch.object(report, "date", Today), \
                patch.object(report, "SNAP", self.state / "snapshot.json"), \
                patch.object(report, "NOTICE_DAYS", 30), patch.object(sys, "argv", ["report.py", *args]), \
                contextlib.redirect_stdout(out):
            report.main(args)
        return out.getvalue()

    def last_scan(self):
        return json.loads((self.state / "last_scan.json").read_text(encoding="utf-8"))

    def history_names(self):
        return sorted(f.name for f in self.hist.glob("*.json"))

    def test_each_run_saves_a_history_file_and_the_snapshot(self):
        self.run_report(DAY1, [record("A")])
        self.assertEqual(self.history_names(), [f"{DAY1}.json"])
        self.assertEqual((self.hist / f"{DAY1}.json").read_text(encoding="utf-8"),
                         (self.state / "snapshot.json").read_text(encoding="utf-8"))

    def test_same_day_rerun_gives_the_same_report_and_last_scan(self):
        self.run_report(DAY1, [record("A"), record("B", "2027-03-01")])
        rows = [record("A"), record("B", "2027-04-01"), record("C")]
        first = self.run_report(DAY2, rows)
        scan1 = self.last_scan()
        second = self.run_report(DAY2, rows)
        scan2 = self.last_scan()
        self.assertEqual(scan1, scan2)
        self.assertEqual(scan2["new"], [report.key(record("C"))])
        self.assertEqual(scan2["changed"], {report.key(record("B")): "2027-03-01"})
        for text in (first, second):
            self.assertIn("## New listings since the last scan (1)", text)
            self.assertIn("## New or changed deadlines (1)", text)
        self.assertTrue((self.root / "reports" / f"{DAY2}-2.md").exists())
        self.assertEqual(self.history_names(), [f"{DAY1}.json", f"{DAY2}.json"])

    def test_rerun_on_the_first_scan_day_is_a_first_scan_again(self):
        self.run_report(DAY1, [record("A")])
        text = self.run_report(DAY1, [record("A"), record("B")])
        self.assertIn("## First scan: 2 listings found", text)
        self.assertEqual(self.last_scan()["new"], [])

    def test_baseline_option_writes_history(self):
        out = self.run_report(DAY1, [record("A")], ["--baseline"])
        self.assertIn("Snapshot saved (1 listing).", out)
        self.assertEqual(self.history_names(), [f"{DAY1}.json"])
        self.assertFalse((self.root / "reports").exists())
        text = self.run_report(DAY2, [record("A"), record("B")])
        self.assertIn("## New listings since the last scan (1)", text)

    def test_legacy_install_with_only_snapshot_json(self):
        legacy = {report.key(record("A")): {"deadline": "2027-03-01", "foundation": "Example Foundation",
                                            "program": "A", "category": "Research stay abroad", "link": ""}}
        snap = self.state / "snapshot.json"
        snap.write_text(json.dumps(legacy), encoding="utf-8")
        old = time.mktime((DAY1 - timedelta(days=7)).timetuple())
        os.utime(snap, (old, old))
        rows = [record("A", "2027-04-01"), record("B")]
        first = self.run_report(DAY1, rows)
        self.assertIn("## New listings since the last scan (1)", first)
        self.assertIn("## New or changed deadlines (1)", first)
        # The legacy snapshot is kept in the history folder with its own date.
        self.assertEqual(self.history_names(), [f"{DAY1 - timedelta(days=7)}.json", f"{DAY1}.json"])
        scan = self.last_scan()
        # A re-run on the same day still compares with the legacy snapshot.
        second = self.run_report(DAY1, rows)
        self.assertEqual(self.last_scan(), scan)
        self.assertIn("## New listings since the last scan (1)", second)

    def test_legacy_snapshot_from_today_is_dated_yesterday(self):
        snap = self.state / "snapshot.json"
        snap.write_text(json.dumps({report.key(record("A")): "2027-06-01"}), encoding="utf-8")
        today = date.today()
        self.run_report(today, [record("A"), record("B")])
        self.assertEqual(self.history_names(), [f"{today - timedelta(days=1)}.json", f"{today}.json"])

    def test_baseline_file_rule(self):
        with patch.object(report, "SNAP", self.state / "snapshot.json"):
            self.assertEqual(report.baseline_file(DAY2), self.state / "snapshot.json")
            self.hist.mkdir()
            (self.hist / f"{DAY2}.json").write_text("{}", encoding="utf-8")
            self.assertIsNone(report.baseline_file(DAY2))
            (self.hist / f"{DAY1}.json").write_text("{}", encoding="utf-8")
            (self.hist / "2027-01-08.json").write_text("{}", encoding="utf-8")
            (self.hist / "2027-01-20.json").write_text("{}", encoding="utf-8")  # After today: not used.
            (self.hist / "notes.json").write_text("{}", encoding="utf-8")  # Not a date: not used.
            self.assertEqual(report.baseline_file(DAY2), self.hist / "2027-01-08.json")

    def test_damaged_history_file_counts_as_first_scan(self):
        self.hist.mkdir()
        (self.hist / f"{DAY1}.json").write_text("{bad", encoding="utf-8")
        text = self.run_report(DAY2, [record("A")])
        self.assertIn("WARNING: state/history/" + f"{DAY1}.json is damaged", text)
        self.assertIn("## First scan", text)

    def test_only_the_newest_history_files_are_kept(self):
        self.hist.mkdir()
        days = [DAY1 - timedelta(days=7 * n) for n in range(1, 31)]
        for d in days:
            (self.hist / f"{d}.json").write_text("{}", encoding="utf-8")
        (self.hist / "keep-me.json").write_text("{}", encoding="utf-8")
        self.run_report(DAY1, [record("A")])
        names = self.history_names()
        dated = [n for n in names if n != "keep-me.json"]
        self.assertEqual(len(dated), report.KEEP_HISTORY)
        self.assertEqual(dated[-1], f"{DAY1}.json")
        self.assertEqual(dated[0], f"{days[report.KEEP_HISTORY - 2]}.json")
        self.assertIn("keep-me.json", names)


if __name__ == "__main__":
    unittest.main()
