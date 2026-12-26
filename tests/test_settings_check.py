"""Tests for the settings check in validate.py."""

import contextlib
import io
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import validate

GOOD = """# Search settings

## Profile

- **Research fields:** biochemistry
- **Goal:** (not specified)

## What to include

- **Grant types:** Research stay abroad, Conference/travel
- **Destinations:** Germany, Europe
- **Internal SDU funds:** no
- **Grants that require membership:** yes
- **Minimum amount:** DKK 10,000
- **Search scope:** broad

Search scope:
- **narrow:** Update only the foundations in the lists below.
- **normal:** Update the foundations in the lists.
- **broad:** Like normal.

## Foundation groups (yes/no)

- **Foundation list:** custom (built from your goal on 2026-12-01)
- **dk_major** (major foundations (Denmark)): yes
  - Foundations: A, B
- **eu** (European programs): no

## Schedule

- **Scan day:** friday
- **Scan time:** 08:30
- **Time zone:** Europe/Copenhagen

## Notifications

- **Notice (days):** 60 days
"""


class SettingsCheckTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def check(self, text, name="settings.md"):
        if name == "settings.md" and (self.root / "settings.local.md").exists():
            (self.root / "settings.local.md").unlink()
        (self.root / name).write_text(text, encoding="utf-8")
        return validate.check_settings(self.root)

    def one(self, section, line):
        """Return the warnings for one line in a section."""
        return self.check(f"# Search settings\n\n## {section}\n\n{line}\n")

    def test_shipped_settings_have_no_warnings(self):
        shutil.copy(ROOT / "settings.md", self.root / "settings.md")
        self.assertEqual(validate.check_settings(self.root), [])

    def test_valid_settings_have_no_warnings(self):
        self.assertEqual(self.check(GOOD), [])
        self.assertEqual(validate.check_settings(self.root / "missing"), [])

    def test_local_settings_replace_shared_settings(self):
        self.check(GOOD + "\n- **Notice (days):** soon\n")
        warnings = self.check(GOOD, "settings.local.md")
        self.assertEqual(warnings, [])

    def test_unknown_key_names_file_line_and_closest_key(self):
        warnings = self.check(GOOD.replace("**Search scope:** broad", "**Serch scope:** broad"),
                              "settings.local.md")
        self.assertEqual(len(warnings), 1)
        line = GOOD.splitlines().index("- **Search scope:** broad") + 1
        self.assertTrue(warnings[0].startswith(f"settings.local.md line {line}: "), warnings[0])
        self.assertIn("'Serch scope' is not known", warnings[0])
        self.assertIn("Did you mean 'Search scope'?", warnings[0])
        self.assertIn("Tell OpenCode the fix, or edit the line.", warnings[0])
        # The scripts read the names with the exact case.
        self.assertIn("Did you mean 'Scan day'?", self.one("Schedule", "- **scan day:** Monday")[0])
        # Without a close match there is no hint.
        warning = self.one("Profile", "- **Favourite colour:** blue")[0]
        self.assertNotIn("Did you mean", warning)

    def test_unknown_keys_outside_the_checked_sections_are_ignored(self):
        self.assertEqual(self.one("Foundations to always include", "- **Remark:** x"), [])

    def test_unreadable_lines_are_reported(self):
        warning = self.one("Schedule", "- **Scan day**: Friday")[0]
        self.assertIn("cannot read this line", warning)
        self.assertIn("Did you mean 'Scan day'?", warning)
        self.assertIn("cannot read this line",
                      self.one("Foundation groups", "- **Foundation list**: standard")[0])

    def test_duplicate_keys(self):
        warnings = self.check(GOOD + "- **Notice (days):** 30\n")
        self.assertEqual(len(warnings), 1)
        self.assertIn("also on line", warnings[0])

    def test_search_scope(self):
        warning = self.one("What to include", "- **Search scope:** nromal")[0]
        self.assertIn("Use narrow, normal or broad. Did you mean 'normal'?", warning)
        self.assertEqual(len(self.one("What to include", "- **Search scope:** wide")), 1)

    def test_minimum_amount(self):
        for value in ("none", "no minimum", "DKK 10,000", "10000", "DKK 10.000", "0"):
            self.assertEqual(self.one("What to include", f"- **Minimum amount:** {value}"), [], value)
        self.assertIn("cannot read the minimum amount",
                      self.one("What to include", "- **Minimum amount:** about ten thousand")[0])
        self.assertIn("cannot read the minimum amount",
                      self.one("What to include", "- **Minimum amount:** 10,00,000")[0])
        self.assertIn("as DKK 1,000", self.one("What to include", "- **Minimum amount:** EUR 1,000")[0])
        self.assertIn("as DKK 10.", self.one("What to include", "- **Minimum amount:** 10k")[0])

    def test_notice_days(self):
        for value in ("0", "400", "two months", "60.5"):
            self.assertEqual(len(self.one("Notifications", f"- **Notice (days):** {value}")), 1, value)
        self.assertIn("The scripts now use 30.",
                      self.one("Notifications", "- **Notice (days):** two months")[0])
        self.assertEqual(self.one("Notifications", "- **Notice (days):** 365"), [])

    def test_grant_types(self):
        warnings = self.one("What to include", "- **Grant types:** Conferences, Research stay abroad, Scholarship")
        self.assertEqual(len(warnings), 2)
        self.assertIn("'Conferences' is not a grant type. The scripts ignore it. "
                      "Did you mean 'Conference/travel'?", warnings[0])
        self.assertIn("Did you mean 'PhD scholarship'?", warnings[1])
        warning = self.one("What to include", "- **Grant types:** xyz")[0]
        self.assertIn("The scripts now show all grant types.", warning)
        self.assertIn("Use one of: Research stay abroad", warning)
        self.assertEqual(self.one("What to include", "- **Grant types:** all"), [])

    def test_group_toggle(self):
        warning = self.one("Foundation groups", "- **eu** (European programs): maybe")[0]
        self.assertIn("The group 'eu' is set to 'maybe'. Use yes or no.", warning)
        self.assertEqual(self.one("Foundation groups", "- **eu** (European programs): No"), [])

    def test_group_names_are_fixed(self):
        warnings = self.one("Foundation groups", "- **dk_majr** (major Danish foundations): yes")
        self.assertEqual(len(warnings), 1)
        self.assertIn("'dk_majr' is not a foundation group.", warnings[0])
        self.assertIn("Did you mean 'dk_major'?", warnings[0])
        warning = self.one("Foundation groups", "- **zebras** (zoo funds): no")[0]
        self.assertIn("The group names are fixed: dk_major,", warning)
        self.assertNotIn("Did you mean", warning)
        # An unknown name with a bad value gives both warnings.
        self.assertEqual(len(self.one("Foundation groups", "- **dk_majr** (x): maybe")), 2)
        for name in validate.GROUPS:
            self.assertEqual(self.one("Foundation groups", f"- **{name}** (description): yes"), [], name)

    def test_build_prints_settings_warnings_once_and_still_builds(self):
        import build
        (self.root / "data").mkdir()
        shutil.copy(ROOT / "template.html", self.root)
        self.check(GOOD.replace("**Search scope:** broad", "**Search scope:** wide"))
        out, err = io.StringIO(), io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(sys, "argv", ["build.py"]), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            build.main()
        self.assertEqual(err.getvalue().count("SETTINGS WARNING: settings.md line"), 1, err.getvalue())
        self.assertIn("Search scope is 'wide'.", err.getvalue())
        self.assertNotIn("SETTINGS WARNING", out.getvalue())
        self.assertTrue((self.root / "dashboard.html").exists())

    def test_yes_no_settings(self):
        warning = self.one("What to include", "- **Internal university funds:** sometimes")[0]
        self.assertIn("'Internal university funds' is 'sometimes'. Use yes or no.", warning)

    def test_worldwide_with_countries(self):
        warning = self.one("What to include", "- **Destinations:** worldwide, Germany")[0]
        self.assertIn("together with Germany", warning)
        self.assertEqual(len(self.one("What to include", "- **Destinations:** Europe, all of it")), 1)
        for value in ("worldwide", "any country", "Germany and Europe"):
            self.assertEqual(self.one("What to include", f"- **Destinations:** {value}"), [], value)

    def test_schedule(self):
        self.assertIn("The scripts now use Monday.", self.one("Schedule", "- **Scan day:** Fryday")[0])
        self.assertIn("The scripts now use 07:00.", self.one("Schedule", "- **Scan time:** 7:00")[0])

    def test_main_prints_warnings_and_keeps_exit_code(self):
        self.check(GOOD.replace("**Search scope:** broad", "**Search scope:** wide"))
        out, err = io.StringIO(), io.StringIO()
        with patch.object(validate, "ROOT", self.root), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = validate.main([])
        self.assertEqual(code, 0)
        self.assertIn("SETTINGS WARNING: settings.md line", err.getvalue())
        self.assertIn("No listings yet", out.getvalue())


if __name__ == "__main__":
    unittest.main()
