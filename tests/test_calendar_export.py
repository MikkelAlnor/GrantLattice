"""Tests for the calendar export: stable event identifiers, alarm and updates."""
import json
from pathlib import Path
import re
import shutil
import subprocess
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

    def test_alarm_uses_notice_days_and_events_can_update(self):
        template = (ROOT / "template.html").read_text(encoding="utf-8")
        ics = template.split('$("#ics").onclick', 1)[1].split('a.download="grant-deadlines.ics"', 1)[0]
        self.assertNotIn("P7D", ics)
        self.assertIn('"TRIGGER:-P"+al+"D"', ics)
        self.assertIn('"SEQUENCE:"+seq', ics)
        self.assertIn('"LAST-MODIFIED:"+stamp', ics)
        self.assertIn('"DTSTAMP:"+stamp', ics)
        self.assertIn("CUR.filter(r=>r._d)", ics)  # listings without a date (rolling) stay out
        self.assertIn("const al=Number(META.notice)>0?Math.round(Number(META.notice)):7", ics)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_alarm_days_fallback(self):
        template = (ROOT / "template.html").read_text(encoding="utf-8")
        line = re.search(r"const al=.*;", template).group(0)
        js = ("const r=[];for(const META of [{notice:21},{notice:'45'},{},{notice:null},{notice:0},{notice:'x'}]){%s r.push([al,seq])}"
              "console.log(JSON.stringify(r))" % line)
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([a for a, _ in out], [21, 45, 7, 7, 7, 7])
        self.assertTrue(all(isinstance(s, int) and 0 < s < 2 ** 31 for _, s in out))


if __name__ == "__main__":
    unittest.main()
