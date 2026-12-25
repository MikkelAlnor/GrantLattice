"""Tests for private settings, profile-driven header text and link checking."""
import contextlib
import io
from pathlib import Path
import json
import socket
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import check_links
import report

PROFILE = """- **Research fields:** history, art history and archaeology (include grants open to all fields)
- **University / faculty:** Aarhus University – Faculty of Arts
- **Grant types:** Research stay abroad, Conference/travel
- **Internal university funds:** no
- **Notice (days):** 45
"""


class SettingsTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n", encoding="utf-8")

    def test_local_settings_override_shared_defaults(self):
        with patch.object(build, "ROOT", self.root):
            self.assertEqual(build.notice_days(), 30)
            (self.root / "settings.local.md").write_text(PROFILE, encoding="utf-8")
            self.assertEqual(build.settings_file().name, "settings.local.md")
            self.assertEqual(build.notice_days(), 45)

    def test_header_and_categories_follow_profile(self):
        (self.root / "settings.local.md").write_text(PROFILE, encoding="utf-8")
        with patch.object(build, "ROOT", self.root):
            meta = build.project_meta()
            title = report.report_title()
        self.assertEqual(meta["focus"], "history, art history, archaeology")
        # The dashboard header is general and has nothing from the profile.
        self.assertEqual(meta["eyebrow"], build.PROJECT["eyebrow"])
        self.assertEqual(meta["subtitle"], build.PROJECT["subtitle"])
        self.assertNotIn("history", meta["eyebrow"] + meta["subtitle"])
        self.assertEqual(meta["active_categories"], ["Research stay abroad", "Conference/travel"])
        self.assertIn("GrantLattice", title)
        self.assertIn("history", title)

    def test_header_does_not_name_the_university(self):
        (self.root / "settings.md").write_text(
            "- **University / faculty:** University of Copenhagen – SCIENCE\n- **Internal university funds:** yes\n",
            encoding="utf-8")
        with patch.object(build, "ROOT", self.root):
            meta = build.project_meta()
        self.assertNotIn("Copenhagen", meta["eyebrow"] + meta["subtitle"])
        self.assertEqual(meta["active_categories"], build.CATS)

    def test_schedule_defaults_and_meta(self):
        with patch.object(build, "ROOT", self.root):
            self.assertEqual(build.schedule({}), {"day": "Monday", "time": "07:00", "tz": "Europe/Copenhagen"})
            meta = build.scan_meta({}, 30)
        self.assertEqual(meta["urgent"], 14)
        self.assertEqual(meta["notice"], 30)
        self.assertIn("JPY", meta["rates"])
        self.assertEqual(meta["rates"], build.RATES)

    def test_schedule_custom_and_invalid_values(self):
        self.assertEqual(build.schedule({"Scan day": "friday", "Scan time": "18:05", "Time zone": "Asia/Tokyo"}),
                         {"day": "Friday", "time": "18:05", "tz": "Asia/Tokyo"})
        self.assertEqual(build.schedule({"Scan day": "Funday", "Scan time": "24:00", "Time zone": "Europe/Paris"}),
                         {"day": "Monday", "time": "07:00", "tz": "Europe/Paris"})
        self.assertEqual(build.schedule({"Scan day": "Saturday", "Scan time": "7:00"}),
                         {"day": "Saturday", "time": "07:00", "tz": "Europe/Copenhagen"})
        self.assertEqual(build.scan_meta({}, 9)["urgent"], 9)

    def test_visible_rows_follow_grant_types(self):
        rows = [{"category": "PhD scholarship"}, {"category": "Research stay abroad"}]
        allowed = [c for c in build.CATS if c != "PhD scholarship"]
        (self.root / "settings.local.md").write_text(
            "- **Grant types:** " + ", ".join(allowed) + "\n", encoding="utf-8")
        with patch.object(build, "ROOT", self.root):
            shown, hidden = build.visible(rows)
        self.assertEqual([r["category"] for r in shown], ["Research stay abroad"])
        self.assertEqual([r["category"] for r in hidden], ["PhD scholarship"])
        with patch.object(build, "ROOT", self.root):
            shown, hidden = build.visible(rows, {"Grant types": "Research stay abroad"})
        self.assertEqual(len(hidden), 1)
        (self.root / "settings.local.md").unlink()
        (self.root / "settings.md").write_text(
            "- **Grant types:** " + ", ".join(build.CATS) + "\n", encoding="utf-8")
        with patch.object(build, "ROOT", self.root):
            shown, hidden = build.visible(rows)
        self.assertEqual(len(shown), 2)
        self.assertEqual(hidden, [])

    def test_report_hides_excluded_grant_types_but_snapshots_all(self):
        rows = [{"foundation": "A", "program": "PhD", "category": "PhD scholarship",
                 "deadline": None, "region": "Unspecified", "amount_text": "", "link": ""},
                {"foundation": "B", "program": "Stay", "category": "Research stay abroad",
                 "deadline": None, "region": "Unspecified", "amount_text": "", "link": ""}]
        (self.root / "settings.local.md").write_text(
            "- **Grant types:** " + ", ".join(c for c in build.CATS if c != "PhD scholarship") + "\n",
            encoding="utf-8")
        with patch.object(report, "ROOT", self.root), \
             patch.object(report, "SNAP", self.root / "state" / "snapshot.json"), \
             patch.object(report, "load", return_value=rows), \
             patch.object(report, "notice_days", return_value=30), \
             patch.object(build, "ROOT", self.root), \
             patch("sys.argv", ["report.py", "--baseline"]), \
             contextlib.redirect_stdout(io.StringIO()):
            report.main()
            with patch("sys.argv", ["report.py"]):
                report.main()
        text = (self.root / "reports" / f"{report.date.today().isoformat()}.md").read_text(encoding="utf-8")
        self.assertIn("1 listings hidden by your profile", text)
        self.assertNotIn("A – PhD", text)
        snap = json.loads((self.root / "state" / "snapshot.json").read_text(encoding="utf-8"))
        self.assertEqual(len(snap), 2)


class LinkCheckTests(unittest.TestCase):
    def test_classifies_answers(self):
        def http_error(code):
            return urllib.error.HTTPError("https://x", code, "x", {}, None)

        cases = [
            (http_error(404), "broken"),
            (http_error(410), "broken"),
            (http_error(429), "manual"),
            (urllib.error.URLError(socket.gaierror("no host")), "broken"),
            (urllib.error.URLError("timed out"), "manual"),
        ]
        for exc, expected in cases:
            with self.subTest(exc=exc), patch("urllib.request.urlopen", side_effect=exc):
                self.assertEqual(check_links.check("https://example.org/")[0], expected)

    def test_head_rejected_then_get_ok(self):
        class Resp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False

        calls = []

        def fake(req, timeout):
            calls.append(req.get_method())
            if req.get_method() == "HEAD":
                raise urllib.error.HTTPError("https://x", 403, "x", {}, None)
            return Resp()

        with patch("urllib.request.urlopen", side_effect=fake):
            self.assertEqual(check_links.check("https://example.org/"), ("ok", "200"))
        self.assertEqual(calls, ["HEAD", "GET"])


if __name__ == "__main__":
    unittest.main()
