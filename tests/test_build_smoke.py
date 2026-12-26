"""Run the real scripts on fixture data in a temporary copy of the project.

The test copies the top-level scripts and files into a temporary folder, adds
tests/fixtures/data/*.json and runs validate.py, report.py --baseline,
report.py and build.py as separate processes, as the weekly scan does.
It never writes to the data/ or state/ folder of the repository.
"""
import csv
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests" / "fixtures" / "data"
# Private or generated files that must not change the result of the test.
SKIP = {"settings.local.md", "dashboard.html", "grants.csv"}
STEPS = (["validate.py"], ["report.py", "--baseline"], ["report.py"], ["build.py"])
SCRIPT = re.compile(r"<script\b([^>]*)>(.*?)</script\s*>", re.I | re.S)
JS_TYPES = ("", "text/javascript", "application/javascript", "module")


def watched(root):
    """Return {path: (size, mtime)} for the files in data/ and state/ of the repository."""
    files = {}
    for folder in ("data", "state"):
        base = root / folder
        for path in base.rglob("*") if base.is_dir() else []:
            if path.is_file():
                st = path.stat()
                files[str(path)] = (st.st_size, st.st_mtime_ns)
    return files


def script_type(attrs):
    m = re.search(r"""\btype\s*=\s*["']?([^"'\s>]+)""", attrs, re.I)
    return m.group(1).lower() if m else ""


class BuildSmokeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.fixture_rows = []
        for path in sorted(FIXTURES.glob("*.json")):
            cls.fixture_rows += json.loads(path.read_text(encoding="utf-8"))
        cls.before = watched(ROOT)
        cls.temp = tempfile.TemporaryDirectory()
        cls.root = Path(cls.temp.name)
        # Copy every top-level script and text file, so new modules need no change here.
        for path in ROOT.iterdir():
            if path.is_file() and path.name not in SKIP and (
                    path.suffix in (".py", ".md", ".html", ".json") or path.name in ("VERSION", "LICENSE")):
                shutil.copy2(path, cls.root / path.name)
        (cls.root / "data").mkdir()
        for path in FIXTURES.glob("*.json"):
            shutil.copy2(path, cls.root / "data" / path.name)
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
        env.pop("PYTHONPATH", None)
        cls.results = []
        for step in STEPS:
            proc = subprocess.run([sys.executable, str(cls.root / step[0])] + step[1:], cwd=str(cls.root), env=env,
                                  stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                  encoding="utf-8", errors="replace", timeout=120)
            cls.results.append((step, proc))
            if proc.returncode:
                break
        html_file = cls.root / "dashboard.html"
        cls.html = html_file.read_text(encoding="utf-8") if html_file.exists() else ""

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def built(self):
        self.assertTrue(self.html, "dashboard.html was not built")
        return self.html

    def injected(self):
        """Return the JSON text that build.py put after 'const DATA=' and 'const META='."""
        html = self.built()
        texts = []
        for marker in ("const DATA=", "const META="):
            self.assertEqual(html.count(marker), 1, marker)
            start = html.index(marker) + len(marker)
            _, end = json.JSONDecoder().raw_decode(html, start)
            texts.append(html[start:end])
        return tuple(texts)

    def test_fixtures_are_realistic(self):
        rows = self.fixture_rows
        self.assertTrue(3 <= len(rows) <= 5)
        types = {r.get("deadline_type") for r in rows}
        self.assertIn("recurring", types)
        self.assertIn("rolling", types)
        self.assertTrue(any(not r["foundation"].isascii() for r in rows))

    def test_scripts_exit_without_errors(self):
        self.assertEqual([step for step, _ in self.results], list(STEPS), "a step failed, so later steps did not run")
        for step, proc in self.results:
            with self.subTest(step=" ".join(step)):
                self.assertEqual(proc.returncode, 0, f"stdout:\n{proc.stdout}\nstderr:\n{proc.stderr}")
                self.assertNotIn("Traceback", proc.stderr)
        self.assertIn(f"Validated {len(self.fixture_rows)} grant records.", self.results[0][1].stdout)
        self.assertIn(f"Snapshot saved ({len(self.fixture_rows)} listings)", self.results[1][1].stdout)

    def test_report_and_state_are_written_in_the_copy(self):
        self.assertTrue((self.root / "state" / "snapshot.json").exists())
        self.assertTrue((self.root / "state" / "last_scan.json").exists())
        self.assertTrue((self.root / "state" / "added.json").exists())
        reports = list((self.root / "reports").glob("*.md"))
        self.assertEqual(len(reports), 1)
        text = reports[0].read_text(encoding="utf-8")
        # --baseline and the report run on the same day: the report has no
        # snapshot from before today, so it is a first-scan summary (report.py baseline_file()).
        self.assertIn(f"First scan: {len(self.fixture_rows)} listings found", text)
        self.assertTrue(any((self.root / "state" / "history").glob("*.json")))

    def test_repository_data_and_state_are_unchanged(self):
        self.assertNotEqual(self.root.resolve(), ROOT)
        self.assertEqual(watched(ROOT), self.before)

    def test_dashboard_and_csv_contain_the_fixture_listings(self):
        html = self.built()
        expected = {(r["foundation"], r["program"]) for r in self.fixture_rows}
        data = json.loads(self.injected()[0])
        self.assertEqual({(r["foundation"], r["program"]) for r in data}, expected)
        for r in self.fixture_rows:
            if not r["foundation"].isascii():
                self.assertIn(r["foundation"], html)  # UTF-8 text survives the build
        csv_file = self.root / "grants.csv"
        self.assertTrue(csv_file.exists())
        with csv_file.open(encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh, delimiter=";"))
        self.assertEqual({(r["foundation"], r["program"]) for r in rows}, expected)

    def test_deadline_types_are_computed(self):
        data = {r["program"]: r for r in json.loads(self.injected()[0])}
        for r in self.fixture_rows:
            row = data[r["program"]]
            with self.subTest(program=r["program"]):
                if r.get("deadline_type") == "recurring":
                    self.assertTrue(row.get("deadline_computed"))
                    self.assertRegex(row["deadline"], r"^\d{4}-(03|09)-01$")
                elif r.get("deadline_type") == "rolling":
                    self.assertIsNone(row["deadline"])
                    self.assertIn(f"at least {r['lead_time_days']} days", row["deadline_rule"])

    def test_injected_data_is_safe(self):
        data_text, meta_text = self.injected()
        for name, text in (("DATA", data_text), ("META", meta_text)):
            with self.subTest(block=name):
                self.assertNotIn("</script", text.lower())
                self.assertNotIn("<!--", text)
                json.loads(text)
        for r in json.loads(data_text):
            with self.subTest(link=r.get("link")):
                parts = urlsplit(r["link"])
                self.assertIn(parts.scheme, ("http", "https"))
                self.assertTrue(parts.hostname)

    def test_dashboard_has_calendar_export(self):
        self.assertIn("BEGIN:VCALENDAR", self.built())

    def test_inline_scripts_parse_in_node(self):
        html = self.built()
        blocks = [(script_type(attrs), body) for attrs, body in SCRIPT.findall(html)
                  if not re.search(r"\bsrc\s*=", attrs, re.I)]
        code = [(kind, body) for kind, body in blocks if kind in JS_TYPES and body.strip()]
        self.assertTrue(code, "no inline JavaScript found in dashboard.html")
        node = shutil.which("node")
        if not node:
            self.skipTest("node is not installed; JavaScript syntax not checked")
        for i, (kind, body) in enumerate(code):
            path = self.root / f"inline-{i}.{'mjs' if kind == 'module' else 'js'}"
            path.write_text(body, encoding="utf-8")
            with self.subTest(script=i):
                proc = subprocess.run([node, "--check", str(path)], stdin=subprocess.DEVNULL,
                                      stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                                      encoding="utf-8", errors="replace", timeout=60)
                self.assertEqual(proc.returncode, 0, proc.stderr)


if __name__ == "__main__":
    unittest.main()
