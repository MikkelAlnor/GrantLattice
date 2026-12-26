"""Check last_checked and state/links.json: validate.py, check_links.py, build.py, report.py and the dashboard badges.

The check_links.py tests replace check() with a stub, so they do not use the network.
"""
import contextlib
from datetime import date
import io
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import check_links
import report
import validate

TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")
TODAY = date(2027, 1, 11)


def record(program, link="https://example.org/a", **extra):
    return {"foundation": "Example Foundation", "program": program, "category": "Research stay abroad",
            "deadline": "2027-06-01", "deadline_note": "Fixed date.", "amount_text": "Up to DKK 5,000.",
            "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
            "research_field": "Biochemistry", "description": "Supports visits.", "link": link,
            "source_verified": True, **extra}


class TempRoot(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        for d in ("data", "state"):
            (self.root / d).mkdir()
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n", encoding="utf-8")

    def write_data(self, rows):
        (self.root / "data" / "a.json").write_text(json.dumps(rows), encoding="utf-8")

    def write_links(self, value):
        text = value if isinstance(value, str) else json.dumps(value)
        (self.root / "state" / "links.json").write_text(text, encoding="utf-8")


class ValidateTests(TempRoot):
    def errors(self, **extra):
        self.write_data([record("A", **extra)])
        return validate.validate(self.root)[0]

    def test_last_checked_is_optional(self):
        self.assertEqual(self.errors(), [])

    def test_past_date_and_today_are_valid(self):
        self.assertEqual(self.errors(last_checked="2026-01-15"), [])
        self.assertEqual(self.errors(last_checked=date.today().isoformat()), [])

    def test_bad_format_is_an_error(self):
        for bad in ("15-01-2026", "2026-02-30", "2026-1-5", 20260115, ""):
            with self.subTest(value=bad):
                errors = self.errors(last_checked=bad)
                self.assertEqual(len(errors), 1)
                self.assertIn("last_checked: must be an ISO date (YYYY-MM-DD)", errors[0])

    def test_future_date_is_an_error(self):
        errors = self.errors(last_checked="2999-01-01")
        self.assertEqual(len(errors), 1)
        self.assertIn("last_checked: 2999-01-01 is in the future", errors[0])


class CheckLinksSaveTests(TempRoot):
    STUB = {"https://ok.org/": ("ok", "200"), "https://gone.org/": ("broken", "404"),
            "https://nohost.org/": ("broken", "host not found"), "https://blocked.org/": ("manual", "403"),
            "https://slow.org/": ("manual", "timeout")}

    def run_main(self, links, argv=()):
        self.write_data([record(f"P{i}", link=u) for i, u in enumerate(links)])
        out = io.StringIO()

        class Today(date):
            @classmethod
            def today(cls): return TODAY
        with patch.object(check_links, "ROOT", self.root), patch.object(check_links, "date", Today), \
                patch.object(check_links, "check", lambda url, timeout=15: self.STUB[url]), \
                contextlib.redirect_stdout(out):
            code = check_links.main(list(argv))
        return code, out.getvalue()

    def saved(self):
        return json.loads((self.root / "state" / "links.json").read_text(encoding="utf-8"))

    def test_results_are_saved(self):
        code, out = self.run_main(list(self.STUB))
        self.assertEqual(code, 1)
        self.assertIn("Checked 5 links: 1 ok, 2 broken, 2 to check by hand.", out)
        day = TODAY.isoformat()
        self.assertEqual(self.saved(), {"date": day, "links": {
            "https://ok.org/": {"status": "ok", "code": 200, "checked": day},
            "https://gone.org/": {"status": "broken", "code": 404, "checked": day},
            "https://nohost.org/": {"status": "broken", "code": None, "checked": day},
            "https://blocked.org/": {"status": "check", "code": 403, "checked": day},
            "https://slow.org/": {"status": "check", "code": None, "checked": day}}})

    def test_exit_code_zero_without_broken_links(self):
        code, _ = self.run_main(["https://ok.org/", "https://blocked.org/"])
        self.assertEqual(code, 0)
        self.assertEqual(set(self.saved()["links"]), {"https://ok.org/", "https://blocked.org/"})

    def test_json_output_is_unchanged_and_the_file_is_saved(self):
        code, out = self.run_main(["https://gone.org/"], ["--json"])
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)[0]["state"], "broken")
        self.assertEqual(self.saved()["links"]["https://gone.org/"]["status"], "broken")

    def test_a_new_run_replaces_old_results(self):
        self.run_main(["https://gone.org/"])
        self.run_main(["https://ok.org/"])
        self.assertEqual(list(self.saved()["links"]), ["https://ok.org/"])


class BuildTests(TempRoot):
    def states(self):
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), contextlib.redirect_stdout(out):
            result = build.link_states()
        return result, out.getvalue()

    def test_missing_file_gives_no_status_and_no_warning(self):
        self.assertEqual(self.states(), ({}, ""))

    def test_damaged_file_is_ignored_with_a_warning(self):
        self.write_links("{not json")
        result, out = self.states()
        self.assertEqual(result, {})
        self.assertIn("WARNING: state/links.json is damaged", out)

    def test_wrong_shape_is_ignored_with_a_warning(self):
        for value in ([], {"date": "2027-01-11"}, {"links": []}):
            with self.subTest(value=value):
                self.write_links(value)
                result, out = self.states()
                self.assertEqual(result, {})
                self.assertIn("WARNING: state/links.json is not a valid link check file. It is ignored.", out)

    def test_invalid_entries_are_left_out(self):
        self.write_links({"date": "2027-01-11", "links": {
            "https://a.org/": {"status": "broken"}, "https://b.org/": {"status": "gone"}, "https://c.org/": "broken"}})
        self.assertEqual(self.states(), ({"https://a.org/": "broken"}, ""))

    def test_build_passes_link_status_and_last_checked(self):
        shutil.copy(ROOT / "template.html", self.root)
        self.write_data([record("Broken", link="https://gone.org/", last_checked="2026-10-01"),
                         record("Fine", link="https://ok.org/"), record("Unknown", link="https://new.org/")])
        self.write_links({"date": "2027-01-11", "links": {
            "https://gone.org/": {"status": "broken", "code": 404, "checked": "2027-01-11"},
            "https://ok.org/": {"status": "ok", "code": 200, "checked": "2027-01-11"}}})
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", TODAY), \
                contextlib.redirect_stdout(io.StringIO()):
            build.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        start = html.index("const DATA=") + len("const DATA=")
        rows = {r["program"]: r for r in json.JSONDecoder().raw_decode(html, start)[0]}
        self.assertEqual(rows["Broken"]["link_status"], "broken")
        self.assertEqual(rows["Broken"]["last_checked"], "2026-10-01")
        self.assertEqual(rows["Fine"]["link_status"], "ok")
        self.assertNotIn("link_status", rows["Unknown"])
        self.assertNotIn("last_checked", rows["Fine"])


class ReportTests(TempRoot):
    def run_report(self):
        class Today(date):
            @classmethod
            def today(cls): return TODAY
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", TODAY), \
                patch.object(report, "ROOT", self.root), patch.object(report, "date", Today), \
                patch.object(report, "SNAP", self.root / "state" / "snapshot.json"), \
                patch.object(report, "NOTICE_DAYS", 30), patch.object(sys, "argv", ["report.py"]), \
                contextlib.redirect_stdout(out):
            report.main()
        return next((self.root / "reports").glob("*.md")).read_text(encoding="utf-8")

    def test_broken_links_section_lists_shown_listings(self):
        self.write_data([record("Broken", link="https://gone.org/"), record("Fine", link="https://ok.org/"),
                         dict(record("Hidden", link="https://gone2.org/"), category="Other")])
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n- **Grant types:** Research stay abroad\n",
                                               encoding="utf-8")
        self.write_links({"date": "2027-01-11", "links": {
            "https://gone.org/": {"status": "broken", "code": 404, "checked": "2027-01-11"},
            "https://gone2.org/": {"status": "broken", "code": 404, "checked": "2027-01-11"},
            "https://ok.org/": {"status": "ok", "code": 200, "checked": "2027-01-11"}}})
        text = self.run_report()
        self.assertIn("## Broken links (1)\n- Example Foundation – Broken · https://gone.org/\n", text)
        self.assertNotIn("gone2.org", text.split("## Broken links")[1])

    def test_no_section_without_broken_links(self):
        self.write_data([record("Fine", link="https://ok.org/")])
        self.write_links({"date": "2027-01-11", "links": {
            "https://ok.org/": {"status": "ok", "code": 200, "checked": "2027-01-11"}}})
        self.assertNotIn("Broken links", self.run_report())

    def test_no_section_without_links_file(self):
        self.write_data([record("Fine", link="https://ok.org/")])
        self.assertNotIn("Broken links", self.run_report())


class TemplateTests(unittest.TestCase):
    def test_badges_and_details_use_existing_styles(self):
        self.assertIn('<span class="b-chg b-brk"', TEMPLATE)
        self.assertIn(".b-brk{color:var(--red);box-shadow:inset 0 0 0 1px var(--red)}", TEMPLATE)
        self.assertIn("linkAge(r)+", TEMPLATE)
        self.assertIn("Last checked: ${fmtD(r.last_checked)}", TEMPLATE)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_link_age_badges_in_node(self):
        lines = [l for l in TEMPLATE.splitlines()
                 if l.startswith(("const D=", "const fmtD=", "const linkAge="))]
        self.assertEqual(len(lines), 3)
        code = "\n".join(["const TODAY=new Date(2027,0,11);", *lines, "console.log(JSON.stringify([",
                          "linkAge({}),",
                          "linkAge({link_status:'broken'}),",
                          "linkAge({link_status:'check',last_checked:'2026-11-16'}),",  # 56 days: no badge
                          "linkAge({last_checked:'2026-11-15'}),",  # 57 days: 8 weeks
                          "linkAge({link_status:'broken',last_checked:'2026-01-15'})]))"])
        out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(out.returncode, 0, out.stderr)
        none, broken, recent, old, both = json.loads(out.stdout)
        self.assertEqual(none, "")
        self.assertEqual(re.sub(r"<[^>]+>", "", broken), "Broken link")
        self.assertEqual(recent, "")
        self.assertEqual(re.sub(r"<[^>]+>", "", old), "Not checked for 8 weeks")
        self.assertIn("Last checked on the official website: 15 Nov 2026", old)
        self.assertEqual(re.sub(r"<[^>]+>", "", both), "Broken linkNot checked for 51 weeks")


if __name__ == "__main__":
    unittest.main()
