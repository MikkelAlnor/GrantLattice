"""Check the single version source: the VERSION file, the build metadata and the dashboard footer."""
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build


class VersionTests(unittest.TestCase):
    def test_version_file_holds_one_version_number(self):
        text = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        self.assertRegex(text, r"^\d+\.\d+\.\d+$")

    def test_build_reads_the_version_file(self):
        self.assertEqual(build.read_version(), (ROOT / "VERSION").read_text(encoding="utf-8").strip())

    def test_missing_version_file_gives_empty_string(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            self.assertEqual(build.read_version(), "")

    def test_template_shows_the_version_in_the_footer(self):
        template = (ROOT / "template.html").read_text(encoding="utf-8")
        self.assertIn('id="footer-version"', template)
        self.assertRegex(template, r"META\.version")

    def test_changelog_starts_with_the_current_version(self):
        version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        first = re.search(r"^## \[?(\d+\.\d+\.\d+)", changelog, re.M)
        self.assertIsNotNone(first)
        self.assertEqual(first.group(1), version)


if __name__ == "__main__":
    unittest.main()
