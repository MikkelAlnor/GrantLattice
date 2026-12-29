"""Check the stale-data banner, the filters in the URL hash, the marks hints and the META fields they use."""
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

TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def between(text, start, end):
    i = text.index(start)
    return text[i:text.index(end, i)]


def run_node(code):
    """Run JavaScript with node and return the JSON that it prints."""
    out = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class MetaTests(unittest.TestCase):
    def test_build_passes_last_scan_and_notice_to_the_dashboard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "state").mkdir()
            shutil.copy(ROOT / "template.html", root)
            (root / "settings.md").write_text("- **Notice (days):** 21\n", encoding="utf-8")
            (root / "data" / "example.json").write_text(json.dumps([{
                "foundation": "Example Foundation", "program": "Visit", "category": "Research stay abroad",
                "deadline": "2027-02-01", "deadline_note": "Apply before departure.", "amount_text": "Up to DKK 5,000.", "amount_max_dkk": 5000,
                "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
                "research_field": "Biochemistry", "description": "Supports visits.", "link": "https://example.org/",
                "source_verified": True}]), encoding="utf-8")
            (root / "state" / "last_scan.json").write_text(json.dumps({"date": "2026-12-12", "new": [], "changed": {}}),
                                                           encoding="utf-8")
            with patch.object(build, "ROOT", root), patch.object(build, "TODAY", date(2027, 1, 1)):
                with contextlib.redirect_stdout(io.StringIO()):
                    build.main()
            html = (root / "dashboard.html").read_text(encoding="utf-8")
        meta = json.loads(re.search(r"const META=(\{.*?\});\n", html).group(1))
        self.assertEqual(meta["last_scan"], "2026-12-12")
        self.assertEqual(meta["notice"], 21)


class TemplateTextTests(unittest.TestCase):
    def test_stale_banner_markup(self):
        for needle in ('id="stale"', 'id="staleCopy"', 'id="staleX"', "After a scan, reload this page.",
                       '<code id="staleP">Run the weekly scan as described in WEEKLY_SCAN.md.</code>',
                       "sessionStorage", "n<=8"):
            self.assertIn(needle, TEMPLATE)

    def test_marks_hints_name_the_import_prompt(self):
        hint = between(TEMPLATE, '<div class="mkhint">', "</div>")
        self.assertIn("Import my marks.", hint)
        self.assertIn("state/marks.json", hint)
        msg = between(TEMPLATE, 'mkMsg(`Saved ', "`)")
        self.assertIn('"Import my marks."', msg)
        self.assertIn("state/marks.json", msg)

    def test_render_writes_and_load_reads_the_hash(self):
        self.assertIn("list(CUR);hashOut();", TEMPLATE)
        self.assertIn('addEventListener("hashchange"', TEMPLATE)
        self.assertIn("hashIn();header();render();", TEMPLATE)


@unittest.skipUnless(NODE, "node is not installed")
class HashStateTests(unittest.TestCase):
    HARNESS = r"""
const CATS=["Research stay abroad","Course/summer school","Other"];
const MKF=[["all"],["interested"],["applied"],["none"],["noskip"],["skip"]];
const SORT={deadline:1,added:1,amount:1,foundation:1};const META={stay:{place:"USA",start:"2027-09-01",end:"2027-12-31"}};
const S0=()=>({cats:new Set(CATS),hz:"all",sort:"deadline",q:"",dest:"",onlynew:false,verified:false,mk:"all",stay:false});let S=S0();
const DATA=[{region:"Denmark"},{region:""}],regionOf=r=>r.region||"Unspecified";
const location={hash:"",pathname:"/g/dashboard.html",search:"",replace(u){this.hash=u}};
const history={replaceState(a,b,u){const i=u.indexOf("#");location.hash=i<0?"":u.slice(i)}};
const snap=()=>({...S,cats:[...S.cats]});
%s
const out={};
S=S0();S.q="embo stay";S.dest="Denmark";S.hz="30";S.cats=new Set(["Course/summer school"]);S.mk="interested";S.onlynew=true;S.verified=true;S.sort="amount";S.stay=true;
hashOut();out.hash=location.hash;const want=snap();S=S0();out.parsed=hashIn();out.round=snap();out.want=want;
location.hash="#hz=abc&sort=evil&mk=bogus&cat=Nope&new=yes&stay=yes&dest=Mars&q=%%20x%%20";out.p2=hashIn();out.invalid=snap();
location.hash="#dest=Unspecified";S=S0();hashIn();out.unspec=S.dest;
S=S0();S.q="keep";location.hash="#listTop";out.anchor=hashIn();out.anchorQ=S.q;
S=S0();location.hash="#listTop";hashOut();out.anchorKept=location.hash;
location.hash="#q=x";S=S0();hashOut();out.cleared=location.hash;
console.log(JSON.stringify(out));
"""

    def test_hash_round_trip_and_invalid_values(self):
        funcs = between(TEMPLATE, "function hashOut(){", '\naddEventListener("hashchange"')
        out = run_node(self.HARNESS % funcs)
        self.assertTrue(out["hash"].startswith("#q=embo+stay&dest=Denmark&hz=30&"))
        self.assertTrue(out["parsed"])
        self.assertEqual(out["round"], out["want"])
        self.assertTrue(out["p2"])
        self.assertEqual(out["invalid"], {"cats": ["Research stay abroad", "Course/summer school", "Other"], "hz": "all",
                                          "sort": "deadline", "q": "x", "dest": "", "onlynew": False, "verified": False,
                                          "mk": "all", "stay": False})
        self.assertEqual(out["unspec"], "Unspecified")   # listings without a region are in "Unspecified"
        self.assertFalse(out["anchor"])
        self.assertEqual(out["anchorQ"], "keep")
        self.assertEqual(out["anchorKept"], "#listTop")
        self.assertEqual(out["cleared"], "")


@unittest.skipUnless(NODE, "node is not installed")
class StaleBannerTests(unittest.TestCase):
    def banner(self, last_scan, days_ago=None, rows=1, hidden_for=None):
        iife = between(TEMPLATE, "// Old data: show a banner", "\n// Filters in the URL hash")
        d = between(TEMPLATE, "const D=s=>", ";\n")
        code = r"""
%s;
const _n=new Date();const TODAY=new Date(_n.getFullYear(),_n.getMonth(),_n.getDate());
const iso=x=>x.getFullYear()+"-"+String(x.getMonth()+1).padStart(2,"0")+"-"+String(x.getDate()).padStart(2,"0");
const ago=%s;let last=%s;if(ago!=null){const x=new Date(TODAY);x.setDate(x.getDate()-ago);last=iso(x)}
const META={last_scan:last},DATA=Array(%d).fill({});const fmtD=x=>"DATE";
const store={};if(%s)store["grantlattice-stale-hidden"]=last;
const sessionStorage={getItem:k=>k in store?store[k]:null,setItem:(k,v)=>{store[k]=String(v)}};
const els={};const $=s=>els[s]||(els[s]={hidden:true,textContent:"",onclick:null});
%s
const shown=!$("#stale").hidden,n=$("#staleN").textContent;if($("#staleX").onclick)$("#staleX").onclick();
console.log(JSON.stringify({shown,n,hiddenAfter:$("#stale").hidden,stored:store["grantlattice-stale-hidden"]===last}));
""" % (d, json.dumps(days_ago), json.dumps(last_scan), rows, "true" if hidden_for else "false", iife)
        return run_node(code)

    def test_shown_when_more_than_8_days_old(self):
        out = self.banner(None, 20)
        self.assertTrue(out["shown"])
        self.assertEqual(out["n"], 20)
        self.assertTrue(out["hiddenAfter"])
        self.assertTrue(out["stored"])
        self.assertTrue(self.banner(None, 9)["shown"])

    def test_hidden_cases(self):
        self.assertFalse(self.banner(None, 8)["shown"])
        self.assertFalse(self.banner(None, 0)["shown"])
        self.assertFalse(self.banner(None, 20, rows=0)["shown"])          # "No listings yet" state
        self.assertFalse(self.banner(None, 20, hidden_for=True)["shown"])  # hidden in this tab
        self.assertFalse(self.banner(None)["shown"])                       # no scan date
        self.assertFalse(self.banner("not a date")["shown"])


if __name__ == "__main__":
    unittest.main()
