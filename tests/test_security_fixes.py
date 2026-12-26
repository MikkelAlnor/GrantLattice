"""Regression tests for the security audit fixes.

The link check tests replace DNS (socket.getaddrinfo) and never open a network connection.
The JavaScript tests run parts of template.html with node (skipped if node is not installed).
"""
import contextlib
from datetime import date, timedelta
import io
import json
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import check_links
import report
import validate

TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")
TODAY = date(2027, 1, 10)


def record(**extra):
    row = {"foundation": "Example Foundation", "program": "Research visit", "category": "Research stay abroad",
           "deadline": "2027-06-01", "deadline_note": "Fixed date.", "amount_text": "Up to DKK 5,000.",
           "amount_max_dkk": 5000, "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
           "research_field": "Biochemistry", "description": "Supports visits.", "link": "https://example.org/a",
           "source_verified": True}
    row.update(extra)
    return row


def js_between(start, end):
    """Return the template text from the line that has *start* up to and including the line that has *end*."""
    a = TEMPLATE.index(start)
    a = TEMPLATE.rindex("\n", 0, a) + 1
    b = TEMPLATE.index("\n", TEMPLATE.index(end, a))
    return TEMPLATE[a:b]


def node(js):
    out = subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=60)
    if out.returncode:
        raise AssertionError(out.stderr)
    return json.loads(out.stdout)


class TempProject(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        for d in ("data", "state"):
            (self.root / d).mkdir(parents=True)
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")

    def write_raw(self, text, name="a.json"):
        (self.root / "data" / name).write_text(text, encoding="utf-8")

    def build(self, *args, skip_validate=False):
        out = io.StringIO()
        patches = [patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", TODAY),
                   patch.object(sys, "argv", ["build.py", *args])]
        if skip_validate:
            patches.append(patch.object(validate, "validate", return_value=([], [])))
        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            stack.enter_context(contextlib.redirect_stdout(out))
            stack.enter_context(contextlib.redirect_stderr(out))
            build.main()
        return out.getvalue()


# ---------------------------------------------------------------- 1. lone surrogates and atomic writes
class LoneSurrogateTests(TempProject):
    SURROGATE_JSON = json.dumps([record()]).replace("Research visit", "Research \\ud800 visit")

    def test_validate_rejects_lone_surrogate_with_file_listing_and_field(self):
        self.write_raw(self.SURROGATE_JSON)
        errors, _ = validate.validate(self.root)
        self.assertTrue(any(e.startswith("a.json[0].program: has text that is not valid Unicode") for e in errors), errors)

    def test_validate_rejects_control_characters_and_line_breaks_in_one_line_fields(self):
        cases = {"foundation": "Bad\x1b[31m", "program": "Two\nlines", "destination": "Tab\there",
                 "description": "Bell\x07"}
        for field, value in cases.items():
            with self.subTest(field=field):
                self.write_raw(json.dumps([record(**{field: value})]))
                errors, _ = validate.validate(self.root)
                self.assertTrue(any(e.startswith(f"a.json[0].{field}: ") for e in errors), errors)
        # Line breaks are fine in the long text fields.
        self.write_raw(json.dumps([record(description="Line one.\nLine two.", eligibility="A\r\nB")]))
        self.assertEqual(validate.validate(self.root)[0], [])

    def test_validate_length_limits(self):
        for field, limit in (("foundation", 300), ("program", 300), ("description", 5000), ("eligibility", 5000)):
            with self.subTest(field=field):
                self.write_raw(json.dumps([record(**{field: "x" * limit})]))
                self.assertEqual(validate.validate(self.root)[0], [])
                self.write_raw(json.dumps([record(**{field: "x" * (limit + 1)})]))
                errors, _ = validate.validate(self.root)
                self.assertIn(f"a.json[0].{field}: is {limit + 1} characters long; the maximum is {limit}", errors)
        self.write_raw(json.dumps([record(link="https://example.org/" + "a" * 2000)]))
        self.assertTrue(any(e.startswith("a.json[0].link:") for e in validate.validate(self.root)[0]))

    def test_build_refuses_the_data_and_keeps_the_state(self):
        (self.root / "state" / "added.json").write_text('{"x|y": "2026-01-01"}', encoding="utf-8")
        self.write_raw(self.SURROGATE_JSON)
        with self.assertRaises(SystemExit):
            self.build()
        self.assertEqual(json.loads((self.root / "state" / "added.json").read_text(encoding="utf-8")), {"x|y": "2026-01-01"})

    def test_build_without_validation_does_not_crash_or_lose_state(self):
        (self.root / "state" / "added.json").write_text('{"x|y": "2026-01-01"}', encoding="utf-8")
        self.write_raw(self.SURROGATE_JSON)
        self.build(skip_validate=True)
        added = json.loads((self.root / "state" / "added.json").read_text(encoding="utf-8"))
        self.assertEqual(added["x|y"], "2026-01-01")
        self.assertIn("example foundation|research \ufffd visit", added)
        csv_text = (self.root / "grants.csv").read_text(encoding="utf-8-sig")
        self.assertEqual(len(csv_text.strip().splitlines()), 2)
        self.assertIn("Research \ufffd visit", (self.root / "dashboard.html").read_text(encoding="utf-8"))
        self.assertFalse(list((self.root / "state").glob("added.json.corrupt-*")))

    def test_report_snapshot_survives_lone_surrogates(self):
        snap = self.root / "state" / "snapshot.json"
        with patch.object(report, "SNAP", snap):
            report.save_snapshot({"k\ud800|p": {"foundation": "F\udfff"}}, TODAY)
            day = report.history_dir() / f"{TODAY.isoformat()}.json"
        for f in (snap, day):
            self.assertEqual(json.loads(f.read_text(encoding="utf-8")), {"k\ufffd|p": {"foundation": "F\ufffd"}})

    def test_atomic_write_keeps_the_old_file_on_failure(self):
        target = self.root / "state" / "x.json"
        target.write_text("old", encoding="utf-8")
        with patch.object(build.os, "replace", side_effect=OSError("disk full")):
            with self.assertRaises(OSError):
                build.atomic_write(target, "new")
        self.assertEqual(target.read_text(encoding="utf-8"), "old")
        self.assertEqual(sorted(p.name for p in target.parent.iterdir()), ["x.json"])  # no temp file left
        build.atomic_write(target, "new \ud800")
        self.assertEqual(target.read_text(encoding="utf-8"), "new \ufffd")

    def test_scripts_do_not_use_write_text_for_outputs(self):
        for name in ("build.py", "report.py", "check_links.py", "validate.py"):
            with self.subTest(name=name):
                code = (ROOT / name).read_text(encoding="utf-8")
                self.assertNotRegex(code, r"\.write_text\(|(?<![\w.])open\([^)]*['\"]w")


# ---------------------------------------------------------------- 2. time zone in the dashboard
class TimeZoneTests(TempProject):
    HOSTILE = 'Europe/X"><img src=x onerror=alert(1)>'

    def test_schedule_accepts_only_known_zone_names(self):
        self.assertEqual(build.schedule({"Time zone": "America/New_York"})["tz"], "America/New_York")
        bad_names = [self.HOSTILE, "<b>", "a" * 100]
        if build.known_time_zones():
            # Without a time zone database (Windows without tzdata), only the name format is checked.
            bad_names.append("Europe/Nowhere")
        for bad in bad_names:
            with self.subTest(bad=bad):
                self.assertEqual(build.schedule({"Time zone": bad})["tz"], "Europe/Copenhagen")

    def test_fallback_without_time_zone_database(self):
        with patch.object(build, "known_time_zones", return_value=frozenset()):
            self.assertEqual(build.schedule({"Time zone": "Etc/GMT+5"})["tz"], "Etc/GMT+5")
            self.assertEqual(build.schedule({"Time zone": self.HOSTILE})["tz"], "Europe/Copenhagen")
            self.assertTrue(validate._value_problem("Time zone", self.HOSTILE))

    def test_settings_check_warns_and_build_uses_default(self):
        (self.root / "settings.local.md").write_text(f"## Schedule\n- **Time zone:** {self.HOSTILE}\n", encoding="utf-8")
        out = self.build()
        self.assertIn("is not known", out)
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        self.assertFalse("img src=x" in html or "Europe/X" in html)
        meta = json.loads(html.split(";const META=", 1)[1].split(";\n", 1)[0])
        self.assertEqual(meta["schedule"]["tz"], "Europe/Copenhagen")

    def test_template_escapes_schedule_values(self):
        self.assertIn("tzLabel=SCHEDULE.tz&&SCHEDULE.tz!==browserTz?` ${esc(SCHEDULE.tz)}`", TEMPLATE)
        self.assertIn('${esc(SCHEDULE.time||"07:00")}${tzLabel}', TEMPLATE)


# ---------------------------------------------------------------- 3 and 4. link check: SSRF and bad links
def fake_dns(*addresses):
    def getaddrinfo(host, port, *a, **k):
        return [(socket.AF_INET6 if ":" in ip else socket.AF_INET, socket.SOCK_STREAM, 6, "",
                 (ip, port) if ":" not in ip else (ip, port, 0, 0)) for ip in addresses]
    return getaddrinfo


class LinkCheckSafetyTests(unittest.TestCase):
    def test_only_https_urls_are_opened(self):
        with patch.object(check_links, "urlopen", side_effect=AssertionError("must not open")):
            for url in ("http://example.org/", "file:///etc/hosts", "ftp://example.org/", "data:,x",
                        "https://", "https://exa mple.org/", "https://example.org/\x1b", ["https://example.org/"], None):
                with self.subTest(url=url):
                    self.assertEqual(check_links.check(url), ("skipped", check_links.SKIPPED))

    def test_non_public_addresses_are_refused(self):
        for ip in ("127.0.0.1", "10.1.2.3", "172.16.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1",
                   "0.0.0.0", "224.0.0.1", "255.255.255.255", "240.0.0.1", "::1", "fe80::1", "fc00::1",
                   "::ffff:127.0.0.1", "2002:7f00:1::1", "ff02::1", "::"):
            with self.subTest(ip=ip), patch("socket.getaddrinfo", fake_dns(ip)):
                with self.assertRaises(check_links.BlockedURL):
                    check_links.public_addresses("host.example", 443)
                # check() stops before any connection is made.
                with patch("socket.socket", side_effect=AssertionError("must not connect")):
                    self.assertEqual(check_links.check("https://host.example/"), ("skipped", check_links.SKIPPED))

    def test_one_private_address_is_enough_to_refuse(self):
        with patch("socket.getaddrinfo", fake_dns("93.184.216.34", "127.0.0.1")):
            with self.assertRaises(check_links.BlockedURL):
                check_links.public_addresses("host.example", 443)
        with patch("socket.getaddrinfo", fake_dns("93.184.216.34", "2606:2800:220:1::1")):
            self.assertEqual(len(check_links.public_addresses("host.example", 443)), 2)

    def test_unknown_host_still_counts_as_broken(self):
        with patch("socket.getaddrinfo", side_effect=socket.gaierror("no host")):
            self.assertEqual(check_links.check("https://nohost.example/"), ("broken", "host not found"))

    def test_redirects_are_checked(self):
        h = check_links.SafeRedirectHandler()
        req = urllib.request.Request("https://example.org/")
        # A redirect to http is tried as https. It never opens an http URL.
        new = h.redirect_request(req, None, 301, "Moved", {}, "http://www.example.org/a?b=1")
        self.assertEqual(new.full_url, "https://www.example.org/a?b=1")
        for target in ("file:///etc/passwd", "ftp://x/", "http://exa mple.org/"):
            with self.subTest(target=target), self.assertRaises(check_links.BlockedURL):
                h.redirect_request(req, None, 302, "Found", {}, target)
        self.assertIsNotNone(h.redirect_request(req, None, 302, "Found", {}, "https://example.org/b"))
        self.assertEqual(h.max_redirections, check_links.MAX_REDIRECTS)
        self.assertLessEqual(check_links.MAX_REDIRECTS, 5)

    def test_connection_to_a_private_address_is_refused_before_connecting(self):
        """A redirect to https://localhost/ passes the URL check, but the connection checks the address first."""
        h = check_links.SafeRedirectHandler()
        new = h.redirect_request(urllib.request.Request("https://public.example/"), None, 302, "Found", {},
                                 "https://localhost/admin")
        self.assertEqual(new.full_url, "https://localhost/admin")
        with patch("socket.getaddrinfo", fake_dns("127.0.0.1")), \
                patch("socket.socket", side_effect=AssertionError("must not connect")):
            with self.assertRaises(check_links.BlockedURL):
                check_links.PublicHTTPSConnection("localhost", 443, timeout=5).connect()
            self.assertEqual(check_links.check("https://localhost/admin"), ("skipped", check_links.SKIPPED))

    def test_opener_has_no_http_file_or_proxy_handlers(self):
        op = check_links.opener()
        self.assertEqual(set(op.handle_open), {"https", "unknown"})
        with self.assertRaises(urllib.error.URLError):
            op.open("file:///etc/hosts")

    def test_main_skips_bad_links_and_reports_them(self):
        class Resp:
            status = 200
            def __enter__(self): return self
            def __exit__(self, *a): return False

        opened = []

        def fake_open(req, timeout):
            opened.append(req.full_url)
            return Resp()

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "a.json").write_text(json.dumps([
                record(program="List", link=["https://example.org/"]),
                record(program="Local", link="http://127.0.0.1/"),
                record(program="Fine", link="https://example.org/ok")]), encoding="utf-8")
            out = io.StringIO()
            with patch.object(check_links, "ROOT", root), patch.object(check_links, "urlopen", fake_open), \
                    contextlib.redirect_stdout(out):
                code = check_links.main([])
            saved = json.loads((root / "state" / "links.json").read_text(encoding="utf-8"))["links"]
        self.assertEqual(code, 0)
        self.assertEqual(opened, ["https://example.org/ok"])
        self.assertIn("Checked 2 links: 1 ok, 0 broken, 0 to check by hand. 1 skipped (not a public https URL).",
                      out.getvalue())
        self.assertEqual(saved["http://127.0.0.1/"], {"status": "check", "code": None, "checked": date.today().isoformat()})
        self.assertNotIn("https://example.org/", saved)


# ---------------------------------------------------------------- 5 and 10. marks files
def marks(entries):
    return {"version": 1, "exported": "2027-01-01", "marks": entries}


class MarksTests(TempProject):
    def setUp(self):
        super().setUp()
        self.downloads = Path(self.temp.name) / "Downloads"
        self.downloads.mkdir()
        env = patch.dict(os.environ, {"GRANTLATTICE_DOWNLOADS": str(self.downloads)})
        env.start()
        self.addCleanup(env.stop)

    def write(self, data, name="grantlattice-marks.json", folder=None):
        f = (folder or self.downloads) / name
        f.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        return f

    def read(self, f):
        with patch.object(build, "TODAY", TODAY), patch.object(build, "date", type("D", (date,), {"today": classmethod(lambda c: TODAY)})):
            return build.read_marks(f)

    def test_future_dates_are_refused(self):
        ok = {"mark": "interested", "note": "", "updated": "2027-01-11"}  # tomorrow is fine (time zones)
        self.assertEqual(self.read(self.write(marks({"a|b": ok}))), {"a|b": ok})
        for bad in ("2027-01-12", "2099-01-01", "2027-02-30", "2027-1-1", 20270101):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                self.read(self.write(marks({"a|b": {**ok, "updated": bad}})))

    def test_keys_must_be_listing_keys(self):
        e = {"mark": "skip", "note": "", "updated": "2027-01-01"}
        for key in ("__proto__", "constructor", "prototype", "no-bar", "a|" + "x" * 1000, "a|b\x1b"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                self.read(self.write(marks({key: e})))

    def test_notes_are_cut_and_large_files_refused(self):
        e = {"mark": "skip", "note": "n" * 6000, "updated": "2027-01-01"}
        self.assertEqual(len(self.read(self.write(marks({"a|b": e})))["a|b"]["note"]), 5000)
        big = self.write(json.dumps(marks({"a|b": e})) + " " * build.MARKS_MAX_BYTES)
        with self.assertRaisesRegex(ValueError, "too large"):
            self.read(big)

    def test_planted_future_file_is_not_imported(self):
        good = self.write(marks({"a|b": {"mark": "applied", "note": "", "updated": "2027-01-05"}}), "grantlattice-marks (1).json")
        os.utime(good, (time.time() - 3600, time.time() - 3600))
        planted = self.write(marks({"a|b": {"mark": "skip", "note": "", "updated": "2027-01-05"}}))
        future = time.time() + 10 * 365 * 86400
        os.utime(planted, (future, future))
        out = self.build("--import-marks")
        self.assertIn(f"Marks file: {good} (1 entry)", out)
        self.assertIn("has a modification time in the future. It is ignored.", out)
        self.assertEqual(json.loads((self.root / "state" / "marks.json").read_text(encoding="utf-8"))["marks"]["a|b"]["mark"],
                         "applied")

    def test_path_and_count_are_printed_before_the_merge(self):
        f = self.write(marks({"a|b": {"mark": "applied", "note": "", "updated": "2027-01-05"},
                              "c|d": {"mark": None, "note": "x", "updated": "2027-01-05"}}))
        out = self.build("--import-marks")
        self.assertLess(out.index(f"Marks file: {f} (2 entries)"), out.index("2 entries added"))

    @unittest.skipUnless(NODE, "node is not installed")
    def test_dashboard_ignores_future_dates_and_prototype_keys(self):
        code = js_between("const MK_KEY=", "mergeMarks(META.saved_marks);")
        js = ("const store={};const localStorage={getItem:k=>store[k]??null,setItem:(k,v)=>{store[k]=v},removeItem:k=>{delete store[k]}};"
              "const META={};const document={getElementById:()=>null};const $=()=>null;\n" + code + "\n"
              "const tomorrow=isoDay(1),later=isoDay(30);"
              "const n1=mergeMarks({'a|b':{mark:'interested',note:'',updated:isoDay()}});"
              "const n2=mergeMarks(JSON.parse('{\"__proto__\":{\"mark\":\"skip\",\"updated\":\"2000-01-01\"},"
              "\"constructor\":{\"mark\":\"skip\"},\"nobar\":{\"mark\":\"skip\"},\"a|b\":{\"mark\":\"skip\",\"note\":\"\",\"updated\":\"'+later+'\"}}'));"
              "const n3=mergeMarks({'c|d':{mark:'skip',note:'',updated:'2027-02-30'}});"
              "console.log(JSON.stringify({n1,n2,n3,ab:MARKS['a|b'].mark,cd:MARKS['c|d'].updated,keys:Object.keys(MARKS),"
              "proto:Object.getPrototypeOf(MARKS),polluted:({}).mark===undefined?false:true,"
              "day:[mkDay(tomorrow),mkDay(later),mkDay('2026-02-29'),mkDay('2024-02-29')]}))")
        r = node(js)
        self.assertEqual(r["n1"], 1)
        self.assertEqual(r["n2"], 0)  # the future date counts as no date, so the local entry stays
        self.assertEqual(r["ab"], "interested")
        self.assertEqual(r["cd"], "")
        self.assertEqual(r["keys"], ["a|b", "c|d"])
        self.assertIsNone(r["proto"])
        self.assertFalse(r["polluted"])
        self.assertEqual(r["day"][1:], ["", "", "2024-02-29"])
        self.assertTrue(r["day"][0])


# ---------------------------------------------------------------- 6. calendar text
class CalendarTextTests(unittest.TestCase):
    @unittest.skipUnless(NODE, "node is not installed")
    def test_every_line_break_is_escaped_and_controls_removed(self):
        line = re.search(r"const tx=.*;", TEMPLATE).group(0)
        url = re.search(r"const icsUrl=.*;", TEMPLATE).group(0)
        js = (line + url + "console.log(JSON.stringify([tx('a\\rBEGIN:VEVENT\\r\\nb\\nc\\u0085d\\u2028e\\u2029f\\u0000g\\u001bh\\u007fi;j,k'),"
              "icsUrl('https://x.org/a'),icsUrl('https://x.org/\\r\\nX:1'),icsUrl('javascript:alert(1)')]))")
        out = node(js)
        self.assertEqual(out[0], "a\\nBEGIN:VEVENT\\nb\\nc\\nd\\ne\\nf" + "ghi\\;j\\,k")
        self.assertNotRegex(out[0], r"[\r\n\x00-\x08\x0b-\x1f\x7f]")
        self.assertEqual(out[1:], ["https://x.org/a", "", ""])


# ---------------------------------------------------------------- 7. terminal and Markdown output
class OutputTests(unittest.TestCase):
    def test_term_safe(self):
        s = "A\x1b[2J\x1b]0;title\x07B\x9b31mC\x00D\u202eE\tF\nG"
        self.assertEqual(build.term_safe(s), "AB31mCDE\tF\nG")
        self.assertEqual(build.term_safe(s, keep_newlines=False), "AB31mCDE F G")

    def test_check_links_prints_no_escape_sequences(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "data").mkdir()
            (root / "data" / "a.json").write_text(json.dumps([record(foundation="Evil\x1b]52;c;AAAA\x07\x1b[2J",
                                                                     program="P\nFAKE LINE")]), encoding="utf-8")
            out = io.StringIO()
            with patch.object(check_links, "ROOT", root), \
                    patch.object(check_links, "check", lambda u, timeout=15: ("broken", "404\x1b[31m")), \
                    contextlib.redirect_stdout(out):
                check_links.main([])
        text = out.getvalue()
        self.assertNotIn("\x1b", text)
        self.assertIn("- [404] a.json: Evil – P FAKE LINE", text)

    def test_markdown_escapes(self):
        self.assertEqual(report.md("[click](https://evil.example) <img src=x>\n\n# Heading `code`"),
                         "\\[click\\](https://evil.example) \\<img src=x\\> # Heading \\`code\\`")
        self.assertEqual(report.md_link("https://example.org/a[1]<b>"), "https://example.org/a%5B1%5D%3Cb%3E")
        self.assertEqual(report.md_link("javascript:alert(1)"), "javascript:alert(1)")
        r = {"deadline": None, "foundation": "F\n## Injected", "program": "[x](https://evil.example)",
             "category": "Other", "region": "Unspecified", "amount_text": "<script>", "link": "https://example.org/"}
        self.assertEqual(report.line(r), "- **no deadline** · F ## Injected – \\[x\\](https://evil.example) [Other] · "
                                         "\\<script\\> · https://example.org/")


# ---------------------------------------------------------------- 8. long whitespace runs
class LongWhitespaceTests(unittest.TestCase):
    @unittest.skipUnless(NODE, "node is not installed")
    def test_short_name_is_fast_on_50000_spaces(self):
        code = js_between("const ABR=[[", "return c||fit(abbr(pre),FF,w)}")
        js = ("const FF='';const tw=s=>s.length*6;"
              "const fit=(s,f,w)=>{if(tw(s,f)<=w)return s;let a=0,b=s.length;while(a<b){const m=(a+b+1)>>1;tw(s.slice(0,m).trimEnd()+'…',f)<=w?a=m:b=m-1}return a?s.slice(0,a).trimEnd()+'…':'…'};\n"
              + code + "\nconst t=Date.now();const r=shortName('A'+' '.repeat(50000)+'B Foundation',50);"
              "console.log(JSON.stringify({ms:Date.now()-t,r,ok:shortName('The Novo Foundation (NNF)',60)}))")
        out = node(js)
        self.assertLess(out["ms"], 500)
        self.assertEqual(out["r"], "A B Fdn.")
        self.assertEqual(out["ok"], "NNF")


# ---------------------------------------------------------------- 9. CSV formulas after spaces
class CsvTests(unittest.TestCase):
    def test_python_helper_checks_after_leading_whitespace(self):
        for v in ("  =1+1", " +1", "\n-1", " \t@cmd", "\u00a0=1"):
            self.assertEqual(build.csv_safe(v), "'" + v)
        self.assertEqual(build.csv_safe("  plain"), "  plain")

    @unittest.skipUnless(NODE, "node is not installed")
    def test_js_helper_checks_after_leading_whitespace(self):
        cs = re.search(r"const cs=(v=>[^,]*?:v)", TEMPLATE).group(1)
        out = node(f"const cs={cs};console.log(JSON.stringify(['  =1+1',' +1','\\t@x','\\rx','a=b','  plain'].map(cs)))")
        self.assertEqual(out, ["'  =1+1", "' +1", "'\t@x", "'\rx", "a=b", "  plain"])


# ---------------------------------------------------------------- 12. .gitignore
class GitignoreTests(unittest.TestCase):
    def test_marks_files_and_env_files_are_ignored(self):
        lines = (ROOT / ".gitignore").read_text(encoding="utf-8").splitlines()
        for rule in ("grantlattice-marks*.json", ".env", ".env.*", "state/", "settings.local.md", "data/*.json"):
            self.assertIn(rule, lines)
        for rule in ("graphify-out/", "AGENTS.md", ".opencode/"):
            self.assertNotIn(rule, lines)


if __name__ == "__main__":
    unittest.main()
