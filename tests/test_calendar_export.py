"""Tests for stable calendar event identifiers."""
from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[1]


class CalendarExportTests(unittest.TestCase):
    def test_uid_hashes_full_listing_key_without_deadline(self):
        template = (ROOT / "template.html").read_text(encoding="utf-8")
        self.assertRegex(template, r'const uidHash=s=>')
        uid_line = re.search(r'const uid=(.*);', template).group(1)
        self.assertIn('uidHash(r._k)', uid_line)
        self.assertNotIn('deadline', uid_line)
        self.assertIn('"gl-"+uidHash(r._k)+"@grantlattice"', uid_line)


if __name__ == "__main__":
    unittest.main()
