"""Check English data, history, dashboard exports and report changes."""
import contextlib
import csv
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
import validate


class PipelineTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "state").mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        self.today = date(2027, 1, 1)

    def record(self, program="Research visit", deadline="2027-01-15"):
        return {
            "foundation": "Example Foundation", "program": program,
            "category": "Research stay abroad", "deadline": deadline,
            "deadline_note": "Apply before departure.", "amount_text": "Up to DKK 5,000.",
            "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan",
            "eligibility": "PhD students", "research_field": "Biochemistry",
            "description": "Supports research visits.", "link": "https://example.org/",
            "source_verified": True,
        }

    def write_data(self, rows):
        (self.root / "data" / "example.json").write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")

    def test_build_preserves_history_and_exports_english_fields(self):
        row = self.record()
        self.write_data([row])
        key = report.key(row)
        # Versions up to 1.0.x kept added.json in the project folder; build.py moves it to state/.
        (self.root / "added.json").write_text(json.dumps({key: "2026-12-22"}), encoding="utf-8")
        (self.root / "state" / "last_scan.json").write_text(json.dumps({
            "date": "2027-01-01", "new": [], "changed": {key: "2027-01-10"},
        }), encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today):
            with contextlib.redirect_stdout(io.StringIO()):
                build.main()
            self.assertEqual(build.notice_days(), 60)
        with (self.root / "grants.csv").open(encoding="utf-8-sig") as file:
            rows = list(csv.DictReader(file, delimiter=";"))
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["added"], "2026-12-22")
        self.assertEqual(rows[0]["status"], "changed deadline")
        self.assertEqual(rows[0]["region"], "Japan")
        self.assertEqual(rows[0]["amount_max_dkk"], "5000.0")
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn('<html lang="en">', html)
        self.assertFalse((self.root / "added.json").exists())
        self.assertEqual(json.loads((self.root / "state" / "added.json").read_text(encoding="utf-8")), {key: "2026-12-22"})
        self.assertIn('"previous_deadline": "2027-01-10"', html)
        self.assertNotIn("/*DATA*/[]", html)
        self.assertNotIn("/*META*/{}", html)
        self.assertNotIn("{{TODAY}}", html)

    def test_build_escapes_script_data_and_substitutes_markers_once(self):
        hostile = '</script><script>alert(1)</script> <!-- {{TODAY}} /*META*/{} \u2028'
        row = self.record()
        row.update(foundation=hostile, program=hostile, description=hostile)
        self.write_data([row])
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today):
            with contextlib.redirect_stdout(io.StringIO()):
                build.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertNotIn("</script><script>alert", html)
        self.assertEqual(html.count("</script>"), html.count("<script"))
        data_text = html.split("const DATA=", 1)[1].split(";const META=", 1)[0]
        data = json.loads(data_text)
        self.assertEqual(data[0]["foundation"], hostile)
        self.assertEqual(data[0]["program"], hostile)
        self.assertEqual(data[0]["description"], hostile)
        meta_text = html.split(";const META=", 1)[1].split(";", 1)[0]
        self.assertEqual(json.loads(meta_text)["built"], self.today.isoformat())
        self.assertIn(f'const BUILT=D("{self.today.isoformat()}")', html)
        self.assertIn("\\u2028", data_text)

    def test_report_distinguishes_new_changed_and_unchanged(self):
        future = (date.today() + timedelta(days=10)).isoformat()
        prior = (date.today() + timedelta(days=5)).isoformat()
        unchanged = self.record("Unchanged", future)
        changed = self.record("Changed", future)
        new = self.record("New", future)
        self.write_data([unchanged, changed, new])
        snapshot = self.root / "state" / "snapshot.json"
        snapshot.write_text(json.dumps({
            report.key(unchanged): future, report.key(changed): prior,
        }), encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", snapshot), patch.object(report, "NOTICE_DAYS", 30):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        scan = json.loads((self.root / "state" / "last_scan.json").read_text(encoding="utf-8"))
        self.assertEqual(scan["new"], [report.key(new)])
        self.assertEqual(scan["changed"], {report.key(changed): prior})
        text = (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")
        self.assertIn("New listings since the last scan (1)", text)
        self.assertIn("New or changed deadlines (1)", text)
        self.assertIn("Deadlines within 30 days (3)", text)

    def test_report_includes_removed_listing(self):
        old_key = "gone foundation|gone program"
        snapshot = self.root / "state" / "snapshot.json"
        snapshot.write_text(json.dumps({old_key: {
            "deadline": None, "foundation": "Gone Foundation", "program": "Gone Program",
            "category": "Other", "link": "https://example.org/gone",
        }}), encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", snapshot), patch.object(report, "load", return_value=[]):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        text = (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")
        scan = json.loads((self.root / "state" / "last_scan.json").read_text(encoding="utf-8"))
        self.assertIn("## Removed since the last scan (1)", text)
        self.assertIn("Gone Foundation – Gone Program", text)
        self.assertEqual(scan["removed"], [old_key])

    def test_report_includes_removed_deadline_but_not_expired_deadline(self):
        removed = self.record("Deadline removed", None)
        expired = self.record("Expired", None)
        snapshot = self.root / "state" / "snapshot.json"
        snapshot.write_text(json.dumps({
            report.key(removed): {"deadline": "2999-01-01", "foundation": removed["foundation"],
                                  "program": removed["program"], "category": removed["category"], "link": removed["link"]},
            report.key(expired): "2000-01-01",
        }), encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", snapshot), patch.object(report, "load", return_value=[removed, expired]):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        text = (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")
        self.assertIn("## Deadline removed (1)", text)
        self.assertIn("(previously: 2999-01-01)", text)
        self.assertNotIn("(previously: 2000-01-01)", text)

    def test_first_scan_summarises_instead_of_listing_everything_as_new(self):
        rows = [self.record("A"), self.record("B")]
        self.write_data(rows)
        snapshot = self.root / "state" / "snapshot.json"
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", snapshot):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        text = (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")
        scan = json.loads((self.root / "state" / "last_scan.json").read_text(encoding="utf-8"))
        self.assertIn("## First scan: 2 listings found", text)
        self.assertNotIn("New listings since the last scan", text)
        self.assertEqual(scan["new"], [])
        self.assertTrue(snapshot.exists())

    def test_build_with_no_data(self):
        shutil.rmtree(self.root / "data")
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today):
            with contextlib.redirect_stdout(io.StringIO()):
                build.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertIn("const DATA=[]", html)
        self.assertIn('id="first"', html)

    def test_load_handles_duplicates_and_past_deadlines(self):
        row = self.record(deadline="2026-12-31")
        self.write_data([row, row])
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", self.today), \
                contextlib.redirect_stdout(out):
            rows = build.load()
        self.assertEqual(out.getvalue().strip(), "WARNING: Example Foundation - Research visit appears twice in "
                                                 "data/example.json. The second copy is left out.")
        self.assertEqual(len(rows), 1)
        self.assertIsNone(rows[0]["deadline"])
        self.assertIn("(listed as 2026-12-31)", rows[0]["deadline_note"])

    def check_data_keys(self, data_dir):
        """Check each record in data_dir/*.json against the schema in validate.py. Return the records."""
        required, optional = set(validate.REQUIRED_FIELDS), set(validate.OPTIONAL_FIELDS)
        rows = []
        for path in sorted(data_dir.glob("*.json")):
            for row in json.loads(path.read_text(encoding="utf-8")):
                self.assertTrue(required <= set(row) <= required | optional,
                                f"{path.name}: missing {sorted(required - set(row))}, "
                                f"unknown {sorted(set(row) - required - optional)}")
                self.assertIn(row["category"], build.CATS)
                self.assertIsInstance(row["source_verified"], bool)
                rows.append(row)
        keys = [report.key(row) for row in rows]
        self.assertEqual(len(keys), len(set(keys)))
        return rows

    def check_history_keys(self, rows, history_file):
        history = json.loads(history_file.read_text(encoding="utf-8"))
        self.assertTrue({report.key(row) for row in rows}.issubset(history))
        for value in history.values():
            date.fromisoformat(value)

    def test_schema_fields_match_validate(self):
        self.assertEqual(set(self.record()), set(validate.REQUIRED_FIELDS))
        self.assertIn("last_checked", validate.OPTIONAL_FIELDS)

    def test_repository_data_and_history_use_the_same_keys(self):
        if not any((ROOT / "data").glob("*.json")):
            self.skipTest("no local listings (data/ is empty until the first scan)")
        rows = self.check_data_keys(ROOT / "data")
        history_file = ROOT / "state" / "added.json"
        if not history_file.exists():
            self.skipTest("no local listing history yet")
        self.check_history_keys(rows, history_file)

    def test_fixture_data_uses_the_same_keys(self):
        """Runs on every copy, also in CI: the test fixtures use every optional field, also last_checked."""
        rows = self.check_data_keys(ROOT / "tests" / "fixtures" / "data")
        self.assertEqual(set().union(*rows) - set(validate.REQUIRED_FIELDS), set(validate.OPTIONAL_FIELDS))

    def test_data_after_a_scan_uses_the_same_keys(self):
        """A record as a scan writes it (with last_checked) and its history entry pass the same checks."""
        checked = (date.today() - timedelta(days=3)).isoformat()
        row = {**self.record(), "deadline_type": "fixed", "last_checked": checked}
        self.write_data([row])
        self.assertEqual(validate.validate(self.root)[0], [])
        rows = self.check_data_keys(self.root / "data")
        self.assertEqual(rows, [row])
        history_file = self.root / "state" / "added.json"
        history_file.write_text(json.dumps({report.key(row): checked}), encoding="utf-8")
        self.check_history_keys(rows, history_file)

    def test_english_destinations(self):
        for destination, expected in {
            "Worldwide": "Worldwide",
            "United Kingdom": "United Kingdom",
            "Germany": "Germany",
            "France": "France",
            "Switzerland": "Switzerland",
            "Nordic and Baltic countries": "Nordic countries",
            "Erasmus+ program countries": "Europe",
            "Region of Southern Denmark": "Denmark",
            "Japan": "Japan",
            "USA": "USA/Canada",
        }.items():
            with self.subTest(destination=destination):
                self.assertEqual(build.region(destination), expected)

    def test_non_ascii_round_trips_through_build_and_report(self):
        row = self.record("Ø é – 🌍")
        row["foundation"] = "Ø Foundation"
        row["destination"] = "Worldwide"
        self.write_data([row])
        snapshot = self.root / "state" / "snapshot.json"
        snapshot.write_text("{}", encoding="utf-8")
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(build, "TODAY", date.today()), patch.object(report, "SNAP", snapshot):
                with contextlib.redirect_stdout(io.StringIO()):
                    build.main()
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        markdown = (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")
        self.assertIn("Ø é – 🌍", html)
        self.assertIn("Ø é – 🌍", markdown)
        self.assertIn("🌍", markdown)


if __name__ == "__main__":
    unittest.main()
