"""Check the planned stay: parsing the setting, the fit rules, META, the report section and the dashboard badge."""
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
import report

TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")
TODAY = date(2027, 1, 1)
STAY = build.parse_stay("USA, September 2027–December 2027")


def row(deadline=None, destination="USA", **extra):
    r = {"foundation": "Example Foundation", "program": "Visit", "category": "Research stay abroad",
         "deadline": deadline, "destination": destination, **extra}
    r["region"] = build.region(destination)
    build.apply_schedule(r, TODAY)
    return r


class ParseStayTests(unittest.TestCase):
    def check(self, text, place, start, end):
        self.assertEqual(build.parse_stay(text), {"place": place, "start": start, "end": end,
                                                 "region": build.region(place)}, text)

    def test_separators_and_month_names(self):
        for text in ("USA, September 2027–December 2027", "USA, September 2027-December 2027",
                     "USA, September 2027 to December 2027", "USA, Sep 2027 – Dec 2027", "USA, Sept. 2027 - Dec. 2027",
                     "USA, september 2027—december 2027", "USA from September 2027 to December 2027"):
            self.check(text, "USA", "2027-09-01", "2027-12-31")

    def test_single_month_and_short_forms(self):
        self.check("Japan, March 2027", "Japan", "2027-03-01", "2027-03-31")
        self.check("Germany, March–June 2027", "Germany", "2027-03-01", "2027-06-30")
        self.check("Australia, November–February 2028", "Australia", "2027-11-01", "2028-02-29")
        self.check("Boston, USA, Feb 2028 to Feb 2028 (4 weeks)", "Boston, USA", "2028-02-01", "2028-02-29")

    def test_no_stay(self):
        for text in (None, "", "(not specified)", "not known yet", "USA, autumn 2027", "USA, 2027",
                     "USA, June 2027–March 2027"):
            self.assertIsNone(build.parse_stay(text), text)


class StayFitTests(unittest.TestCase):
    def fit(self, r, today=TODAY, stay=STAY):
        return build.stay_fit(r, stay, today)

    def test_fixed_deadline(self):
        self.assertEqual(self.fit(row("2027-05-01")), "fits")
        self.assertEqual(self.fit(row("2027-09-01")), "fits")          # on the start day
        self.assertEqual(self.fit(row("2027-01-01")), "fits")          # today
        self.assertEqual(self.fit(row("2027-09-02")), "too_late")
        self.assertEqual(self.fit(row(None, deadline_type="fixed")), "unknown")

    def test_past_deadline_is_unknown(self):
        self.assertEqual(self.fit(row("2026-12-01")), "unknown")

    def test_recurring_uses_the_next_date(self):
        r = row(None, deadline_type="recurring", recurrence=["03-01", "11-01"])
        self.assertEqual(r["deadline"], "2027-03-01")
        self.assertEqual(self.fit(r), "fits")
        self.assertEqual(self.fit(row(None, deadline_type="recurring", recurrence=["10-15"])), "too_late")

    def test_rolling_uses_the_lead_time(self):
        r = row(None, deadline_type="rolling", lead_time_days=60)          # apply by 2027-07-03
        self.assertEqual(self.fit(r), "fits")
        self.assertEqual(self.fit(r, today=date(2027, 7, 3)), "fits")
        self.assertEqual(self.fit(r, today=date(2027, 7, 4)), "too_late")
        self.assertEqual(build.stay_last_date(r, STAY), date(2027, 7, 3))
        self.assertEqual(self.fit(row(None, deadline_type="rolling")), "unknown")

    def test_per_event_is_unknown(self):
        self.assertEqual(self.fit(row(None, deadline_type="per-event")), "unknown")
        self.assertEqual(self.fit(row("2027-05-01", deadline_type="per-event")), "unknown")

    def test_destination(self):
        self.assertIsNone(self.fit(row("2027-05-01", "Japan")))
        self.assertIsNone(self.fit(row("2027-10-01", "Japan")))
        self.assertEqual(self.fit(row("2027-05-01", "worldwide")), "fits")
        self.assertEqual(self.fit(row("2027-05-01", "")), "fits")
        self.assertEqual(self.fit(row("2027-05-01", "United States or Canada")), "fits")  # same region
        germany = build.parse_stay("Heidelberg, Germany, May 2027")
        self.assertEqual(self.fit(row("2027-03-01", "EU member states"), stay=germany), "fits")
        self.assertIsNone(self.fit(row("2027-03-01", "France"), stay=germany))
        boston = build.parse_stay("Boston, May 2027")
        self.assertEqual(self.fit(row("2027-03-01", "Boston area labs"), stay=boston), "fits")
        self.assertIsNone(self.fit(row("2027-03-01", "Chicago labs"), stay=boston))

    def test_no_stay(self):
        self.assertIsNone(build.stay_fit(row("2027-05-01"), None, TODAY))


class BuildAndReportTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()
        (self.root / "state").mkdir()
        shutil.copy(ROOT / "template.html", self.root)

    def setup(self, stay, rows):
        (self.root / "settings.md").write_text(f"- **Planned stay:** {stay}\n- **Notice (days):** 30\n", encoding="utf-8")
        base = {"category": "Research stay abroad", "deadline_note": "Test listing.", "amount_text": "DKK 5,000", "amount_max_dkk": 5000,
                "duration": "1 month", "eligibility": "PhD students", "research_field": "Biochemistry",
                "description": "Supports visits.", "link": "https://example.org/", "source_verified": True}
        (self.root / "data" / "example.json").write_text(json.dumps([{**base, **r} for r in rows]), encoding="utf-8")

    def rows(self, year):
        return [{"foundation": "B Foundation", "program": "Late", "deadline": f"{year}-10-01", "destination": "USA"},
                {"foundation": "C Foundation", "program": "Early", "deadline": f"{year}-03-01", "destination": "USA"},
                {"foundation": "A Foundation", "program": "Rolling", "deadline": None, "deadline_type": "rolling",
                 "lead_time_days": 60, "destination": "worldwide"},
                {"foundation": "D Foundation", "program": "Japan", "deadline": f"{year}-03-01", "destination": "Japan"}]

    def build(self):
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", TODAY):
            with contextlib.redirect_stdout(io.StringIO()):
                build.main()
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        meta = json.loads(re.search(r"const META=(\{.*?\});", html).group(1))
        data = json.loads(re.search(r"const DATA=(\[.*?\]);const META", html).group(1))
        return meta, {r["program"]: r for r in data}

    def report(self):
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root):
            with patch.object(report, "SNAP", self.root / "state" / "snapshot.json"):
                with contextlib.redirect_stdout(io.StringIO()):
                    report.main()
        return (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")

    def test_meta_and_fit_values(self):
        self.setup("USA, September 2027–December 2027", self.rows(2027))
        meta, data = self.build()
        self.assertEqual(meta["stay"], {"place": "USA", "start": "2027-09-01", "end": "2027-12-31", "region": "USA/Canada"})
        self.assertEqual({k: r["stay_fit"] for k, r in data.items()},
                         {"Late": "too_late", "Early": "fits", "Rolling": "fits", "Japan": None})
        self.assertNotIn("hidden", data["Late"])  # the fit never hides a listing

    def test_no_stay_changes_nothing(self):
        self.setup("(not specified)", self.rows(2027))
        meta, data = self.build()
        self.assertNotIn("stay", meta)
        self.assertFalse(any("stay_fit" in r for r in data.values()))
        self.assertNotIn("Fits your planned stay", self.report())

    def test_report_section(self):
        self.setup("USA, September 2999–December 2999", self.rows(2999))
        text = self.report()
        self.assertIn("## Fits your planned stay (2)", text)
        section = text.split("## Fits your planned stay (2)")[1].split("\n## ")[0]
        self.assertIn("Planned stay: USA, 2999-09-01 to 2999-12-31.", section)
        early, rolling = section.index("C Foundation – Early"), section.index("A Foundation – Rolling")
        self.assertLess(early, rolling)                       # sorted by date: 2999-03-01, then 2999-07-03
        self.assertIn("**2999-07-03 (rolling, 60 days before the stay)**", section)
        self.assertNotIn("Late", section.split("\n1 listing")[0])
        self.assertNotIn("Japan", section)
        self.assertIn("1 listing is too late for your stay: the next deadline is after the stay starts.", section)
        self.assertLess(text.index("## Fits your planned stay"), text.index("## Deadlines within"))


class TemplateTests(unittest.TestCase):
    def test_filter_badge_and_hash(self):
        for needle in ('id="stayfit"', 'id="stayTog" hidden', "Fits my stay", 'if(S.stay&&r.stay_fit!=="fits")return false;',
                       'if(S.stay)p.set("stay","1");', 's.stay=!!META.stay&&g("stay")==="1";', "stayBadge(r)+",
                       'id="lgStay" hidden', ".tog[hidden]"):
            self.assertIn(needle, TEMPLATE)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_badge_text(self):
        i = TEMPLATE.index("// Planned stay: build.py")
        block = TEMPLATE[i:TEMPLATE.index("const recText", i)]
        code = r"""
const esc=s=>String(s),fmtD=s=>"D"+s;let META={stay:{place:"USA",start:"2027-09-01",end:"2027-12-31"}};
%s
const out={fits:stayBadge({stay_fit:"fits"}),late:stayBadge({stay_fit:"too_late"}),unknown:stayBadge({stay_fit:"unknown"}),none:stayBadge({stay_fit:null}),text:stayText()};
META={};out.nostay=stayBadge({stay_fit:"fits"});console.log(JSON.stringify(out));
""" % block
        proc = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertIn('class="b-fit"', out["fits"])
        self.assertIn(">Fits your stay<", out["fits"])
        self.assertIn(">Too late for your stay<", out["late"])
        self.assertEqual((out["unknown"], out["none"], out["nostay"]), ("", "", ""))
        self.assertEqual(out["text"], "USA, D2027-09-01 to D2027-12-31")


if __name__ == "__main__":
    unittest.main()
