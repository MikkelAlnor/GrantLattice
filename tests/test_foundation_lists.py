"""Foundation lists in the profile, the discovery group and the 'New foundations' report section."""
import contextlib
import io
import json
from pathlib import Path
import re
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import report

GROUPS = ("dk_major", "dk_grants", "sdu", "phd_project", "bilateral", "eu", "international")


def standard_settings():
    with patch.object(build, "settings_file", lambda: ROOT / "settings.md"):
        return build.settings()


class StandardListTests(unittest.TestCase):
    def test_settings_md_holds_the_standard_list(self):
        s = standard_settings()
        self.assertEqual(s["_groups"], {g: True for g in (*GROUPS, "discovered")})
        self.assertEqual(s["Foundation list"], "standard")
        self.assertEqual(s["Goal"], "(not specified)")
        text = (ROOT / "settings.md").read_text(encoding="utf-8")
        for g in GROUPS:
            # Each group line is followed by its Foundations list.
            self.assertRegex(text, r"- \*\*" + g + r"\*\* \([^)]*\): yes\n  - Foundations: \S")
        self.assertNotRegex(text, r"- \*\*discovered\*\*[^\n]*\n  - Foundations:")

    def test_scan_instructions_have_no_field_specific_foundations(self):
        text = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        for name in ("Knud Højgaard", "EMBO exchange", "Biochemical Society", "biochemistry"):
            self.assertNotIn(name, text)
        self.assertIn("## Instructions for the discovery agent", text)
        self.assertRegex(text, r"\| `discovered` \| Mid-size \|")
        self.assertIn("`state/previous/data/*.json`", text)
        for scope, n in (("narrow", 3), ("normal", 10), ("broad", 25)):
            self.assertIn(f"{n} ({scope})" if scope != "narrow" else "3 new foundations (narrow)", text)

    def test_scan_selects_models_by_size_not_by_name(self):
        # The scan works with every provider: it selects a small and a mid-size model, not a named model.
        text = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        setup = (ROOT / "SETUP.md").read_text(encoding="utf-8")

        def step(n):
            return re.search(rf"^{n}\. .*?(?=^{n + 1}\. |^## )", text, re.S | re.M).group(0)

        self.assertIn("**Small model:**", step(3))
        self.assertIn("**Mid-size model:**", step(3))
        self.assertIn("use the model of this session", step(3))
        self.assertIn("Use the small model from step 3.", step(6))
        self.assertIn("full model IDs of the small and the mid-size model", step(9))
        self.assertIn("Use the mid-size model. Select it as step 3 of `WEEKLY_SCAN.md` describes.", setup)
        for group in (*GROUPS, "discovered"):
            self.assertRegex(text, rf"\| `{group}` \| (Small|Mid-size) \|")
        for doc in (text, setup):
            self.assertNotRegex(doc, r"(?i)\b(use|select) an? (haiku|sonnet|opus)\b")

    def test_setup_asks_for_the_foundation_list(self):
        text = (ROOT / "SETUP.md").read_text(encoding="utf-8")
        self.assertIn("Build a list from my goal", text)
        self.assertIn("## Instructions for the OpenCode agent: build a foundation list", text)
        self.assertIn("| Foundation list | **Foundation list**", text)

    def test_discovered_group_can_be_switched_off(self):
        s = {**standard_settings(), "_groups": {"discovered": False}}
        p = build.profile_filters(s)
        row = {"foundation": "New Foundation", "category": "Research stay abroad", "source_file": "discovered"}
        self.assertEqual(build.hide_reason(row, p), "group off: discovered")

    def test_dashboard_profile_shows_goal_and_list(self):
        labels = [label for _, label in build.PROJECT["profile_fields"]]
        self.assertIn("Goal", labels)
        self.assertIn("Foundation list", labels)


class NewFoundationReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for d in ("data", "state"):
            (self.root / d).mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        self.snap = self.root / "state" / "snapshot.json"

    def record(self, foundation, program):
        return {"foundation": foundation, "program": program, "category": "Research stay abroad",
                "deadline": None, "deadline_note": "Not published.", "amount_text": "DKK 5,000.",
                "amount_max_dkk": 5000, "duration": "1 month", "destination": "Germany",
                "eligibility": "PhD students", "research_field": "All", "description": "Supports visits.",
                "link": "https://example.org/", "source_verified": True}

    def run_report(self, files, snapshot, settings="- **Notice (days):** 30\n"):
        (self.root / "settings.md").write_text(settings, encoding="utf-8")
        for name, rows in files.items():
            (self.root / "data" / f"{name}.json").write_text(json.dumps(rows), encoding="utf-8")
        if snapshot is not None:
            self.snap.write_text(json.dumps(snapshot), encoding="utf-8")
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root), \
                patch.object(report, "SNAP", self.snap), patch.object(sys, "argv", ["report.py"]):
            with contextlib.redirect_stdout(out):
                report.main()
        return out.getvalue()

    def snapshot(self, *rows):
        return {report.key(r): {"deadline": None, "foundation": r["foundation"], "program": r["program"],
                                "category": r["category"], "link": r["link"]} for r in rows}

    def test_new_foundation_is_reported_once(self):
        old = self.record("Known Foundation", "Travel grant")
        text = self.run_report(
            {"eu": [old, self.record("Known Foundation", "New program")],
             "discovered": [self.record("Fresh Foundation", "Stay grant"), self.record("Fresh Foundation", "Course grant")]},
            self.snapshot(old))
        self.assertIn("## New foundations since the last scan (1)", text)
        self.assertIn("- **Fresh Foundation**: Stay grant; Course grant · found by the search for new foundations", text)
        self.assertIn('"Exclude <foundation>"', text)
        # A new program of a known foundation is a new listing, not a new foundation.
        self.assertNotIn("- **Known Foundation**:", text)
        self.assertIn("## New listings since the last scan (3)", text)
        scan = json.loads((self.root / "state" / "last_scan.json").read_text(encoding="utf-8"))
        self.assertEqual(scan["new_foundations"], ["Fresh Foundation"])

    def test_hidden_new_foundation_is_counted(self):
        old = self.record("Known Foundation", "Travel grant")
        text = self.run_report({"eu": [old], "discovered": [self.record("Fresh Foundation", "Stay grant")]},
                               self.snapshot(old),
                               settings="- **Notice (days):** 30\n- **discovered** (new foundations): no\n")
        self.assertIn("## New foundations since the last scan (0)", text)
        self.assertIn("Also 1 new foundation hidden by your profile (group off: discovered: 1).", text)

    def test_first_scan_has_no_new_foundation_section(self):
        text = self.run_report({"discovered": [self.record("Fresh Foundation", "Stay grant")]}, None)
        self.assertNotIn("New foundations", text)
        self.assertIn("## First scan", text)


if __name__ == "__main__":
    unittest.main()
