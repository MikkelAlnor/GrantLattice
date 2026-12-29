"""Fixes in build.py and template.html from the cross-platform new-user test (2026-12-27).

- The Downloads folder: GRANTLATTICE_DOWNLOADS, the Windows registry, XDG user-dirs, and a folder that cannot be read.
- A grants.csv that another program (Excel) has locked.
- Settings and data files that are not UTF-8 or have a BOM.
- --help and unknown arguments.
- A rolling deadline before the planned stay: the dashboard and the report show and count the same date.
- The empty dashboard, the red dot and singular/plural texts in template.html.
- Whole amounts in grants.csv and an absolute ROOT.
"""
import contextlib
import csv
from datetime import date, timedelta
import io
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import report
import validate

TEMPLATE = (ROOT / "template.html").read_text(encoding="utf-8")
NODE = shutil.which("node")


def record(**extra):
    """A listing as a scan writes it. With another destination and no countries, it is like a listing from an older scan."""
    r = {"foundation": "Example Foundation", "program": "Visit", "category": "Research stay abroad",
         "deadline": "2099-01-15", "deadline_note": "Fixed date.", "amount_text": "DKK 14,920",
         "amount_max_dkk": 14920, "duration": "1 month", "destination": "Japan", "eligibility": "PhD students",
         "research_field": "Biochemistry", "description": "Supports visits.", "link": "https://example.org/",
         "source_verified": True}
    if "destination" not in extra:
        r["countries"] = ["JP"]
    r.update(extra)
    return r


def marks_file(key="example foundation|visit", updated="2026-12-01"):
    return json.dumps({"version": 1, "exported": updated,
                       "marks": {key: {"mark": "interested", "note": "", "updated": updated}}})


class TempProject(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        for d in ("data", "state"):
            (self.root / d).mkdir(parents=True)
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n", encoding="utf-8")

    def write_data(self, rows, name="a.json", encoding="utf-8"):
        (self.root / "data" / name).write_text(json.dumps(rows, ensure_ascii=False), encoding=encoding)

    def build(self, *args, today=date(2027, 1, 1)):
        out, err = io.StringIO(), io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", today), \
                contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            build.main(list(args))
        return out.getvalue(), err.getvalue()

    def dashboard_rows(self):
        html = (self.root / "dashboard.html").read_text(encoding="utf-8")
        return {r["program"]: r for r in json.loads(re.search(r"const DATA=(\[.*?\]);const META", html).group(1))}

    def run_report(self):
        with patch.object(build, "ROOT", self.root), patch.object(report, "ROOT", self.root), \
                patch.object(report, "SNAP", self.root / "state" / "snapshot.json"), \
                patch.object(report, "NOTICE_DAYS", 30), patch.object(sys, "argv", ["report.py"]), \
                contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            report.main()
        return (self.root / "reports" / f"{date.today()}.md").read_text(encoding="utf-8")

    def leftovers(self):
        return sorted(p.name for p in self.root.rglob("*.tmp"))


# ---------------------------------------------------------------- 3. the Downloads folder
class DownloadsFolderTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.home = self.base / "home"
        (self.home / ".config").mkdir(parents=True)
        env = patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("GRANTLATTICE_DOWNLOADS", None)
        os.environ.pop("XDG_CONFIG_HOME", None)
        home = patch.object(build.Path, "home", return_value=self.home)
        home.start()
        self.addCleanup(home.stop)

    def user_dirs(self, text):
        (self.home / ".config" / "user-dirs.dirs").write_text(text, encoding="utf-8")

    def test_user_dirs_parsing(self):
        cases = [
            ('XDG_DESKTOP_DIR="$HOME/Skrivebord"\nXDG_DOWNLOAD_DIR="$HOME/Hentede filer"\n', self.home / "Hentede filer"),
            ('# a comment\nXDG_DOWNLOAD_DIR="$HOME/"\n', None),        # "$HOME/" alone: no download folder
            ('XDG_DOWNLOAD_DIR="$HOME"\n', None),
            ('XDG_DOWNLOAD_DIR="/srv/downloads"\n', Path("/srv/downloads")),
            ('XDG_DOWNLOAD_DIR="$HOME/a"\nXDG_DOWNLOAD_DIR="$HOME/b"\n', self.home / "b"),  # the last line wins
            ('XDG_DOWNLOAD_DIR="${HOME}/Downloads 2"  # moved\n', self.home / "Downloads 2"),
            ('XDG_DOWNLOAD_DIR="$HOME/Say \\"hi\\""\n', self.home / 'Say "hi"'),
            ('XDG_DOWNLOAD_DIR="$HOMEX/a"\n', None),
            ('XDG_DOWNLOAD_DIR=relative\n', None),
            ("", None),
        ]
        for text, expected in cases:
            with self.subTest(text=text):
                self.user_dirs(text)
                self.assertEqual(build.xdg_downloads(), expected)
        (self.home / ".config" / "user-dirs.dirs").unlink()
        self.assertIsNone(build.xdg_downloads())

    def test_xdg_config_home(self):
        config = self.base / "config"
        config.mkdir()
        (config / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Téléchargements"\n', encoding="utf-8")
        os.environ["XDG_CONFIG_HOME"] = str(config)
        self.assertEqual(build.xdg_downloads(), self.home / "Téléchargements")
        # A relative XDG_CONFIG_HOME is not valid, so ~/.config is used.
        os.environ["XDG_CONFIG_HOME"] = "config"
        self.user_dirs('XDG_DOWNLOAD_DIR="$HOME/Hentede filer"\n')
        self.assertEqual(build.xdg_downloads(), self.home / "Hentede filer")

    def test_linux_uses_the_user_dirs_folder_if_it_exists(self):
        self.user_dirs('XDG_DOWNLOAD_DIR="$HOME/Hentede filer"\n')
        self.assertEqual(build.downloads_folder(platform="linux"), self.home / "Downloads")
        (self.home / "Hentede filer").mkdir()
        self.assertEqual(build.downloads_folder(platform="linux"), self.home / "Hentede filer")
        self.assertEqual(build.downloads_folder(platform="darwin"), self.home / "Downloads")  # macOS: ~/Downloads

    def test_env_override_comes_first(self):
        self.user_dirs('XDG_DOWNLOAD_DIR="$HOME/Hentede filer"\n')
        (self.home / "Hentede filer").mkdir()
        os.environ["GRANTLATTICE_DOWNLOADS"] = str(self.base / "mine")
        for platform in ("linux", "win32", "darwin"):
            self.assertEqual(build.downloads_folder(platform=platform), self.base / "mine")
        os.environ["GRANTLATTICE_DOWNLOADS"] = "  "  # blank: not set
        self.assertEqual(build.downloads_folder(platform="linux"), self.home / "Hentede filer")

    def fake_winreg(self, value=None, error=None):
        calls = []

        class Key:
            def __enter__(self):
                return self

            def __exit__(self, *exc):
                return False

        def open_key(root, path):
            calls.append((root, path))
            if error:
                raise error
            return Key()

        def query_value(key, name):
            calls.append(name)
            return value, 2  # REG_EXPAND_SZ

        return types.SimpleNamespace(HKEY_CURRENT_USER="HKCU", OpenKey=open_key, QueryValueEx=query_value), calls

    def test_windows_registry(self):
        moved = self.base / "OneDrive" / "Overførsler"
        moved.mkdir(parents=True)
        os.environ["GL_TEST_ONEDRIVE"] = str(self.base / "OneDrive")
        winreg, calls = self.fake_winreg(value="%GL_TEST_ONEDRIVE%" + os.sep + "Overførsler")
        with patch.dict(sys.modules, {"winreg": winreg}):
            self.assertEqual(build.downloads_folder(platform="win32"), moved)
        self.assertEqual(calls, [("HKCU", r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"),
                                 "{374DE290-123F-4565-9164-39C4925E467B}"])

    def test_windows_registry_problems_fall_back_to_home_downloads(self):
        for winreg in (self.fake_winreg(error=OSError("no such key"))[0],
                       self.fake_winreg(value=str(self.base / "gone"))[0],  # the folder does not exist
                       self.fake_winreg(value="")[0],
                       None):                                               # no winreg module: import fails
            with self.subTest(winreg=winreg), patch.dict(sys.modules, {"winreg": winreg}):
                self.assertEqual(build.downloads_folder(platform="win32"), self.home / "Downloads")
        with patch.dict(sys.modules, {"winreg": None}):
            self.assertIsNone(build.windows_downloads())


class UnreadableDownloadsTests(TempProject):
    """macOS can block the Downloads folder for OpenCode. Path.glob() hides that error; find_marks_file() must not."""

    def setUp(self):
        super().setUp()
        self.downloads = Path(self.temp.name) / "Downloads"
        self.downloads.mkdir()
        (self.downloads / "grantlattice-marks.json").write_text(marks_file(), encoding="utf-8")
        env = patch.dict(os.environ, {"GRANTLATTICE_DOWNLOADS": str(self.downloads)})
        env.start()
        self.addCleanup(env.stop)
        real = os.listdir

        def listdir(path):
            if Path(path) == self.downloads:
                raise PermissionError(1, "Operation not permitted", str(path))
            return real(path)
        blocked = patch.object(build.os, "listdir", side_effect=listdir)
        blocked.start()
        self.addCleanup(blocked.stop)

    def import_marks(self):
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", date(2027, 1, 1)), \
                contextlib.redirect_stdout(out):
            build.import_marks()
        return out.getvalue()

    def test_blocked_folder_gives_its_own_message(self):
        unreadable = []
        with patch.object(build, "ROOT", self.root):
            self.assertIsNone(build.find_marks_file(unreadable=unreadable))
        self.assertEqual([folder for folder, _ in unreadable], [self.downloads])
        out = self.import_marks()
        self.assertIn(f"OpenCode is not allowed to read your Downloads folder ({self.downloads}).", out)
        self.assertIn("Or move the saved marks file into the GrantLattice folder and try again.", out)
        self.assertIn(f"No saved marks file found in {self.root}. ", out)
        self.assertIn(f"put it in the GrantLattice folder, or run: {build.PYTHON_CMD} build.py --import-marks PATH", out)
        self.assertNotIn("Click 'Save my marks'", out)  # the file was saved; it cannot be read
        self.assertFalse((self.root / "state" / "marks.json").exists())

    def test_the_project_folder_is_still_searched(self):
        (self.root / "grantlattice-marks.json").write_text(marks_file(), encoding="utf-8")
        out = self.import_marks()
        self.assertIn("OpenCode is not allowed to read your Downloads folder", out)
        self.assertIn(f"Marks file: {self.root / 'grantlattice-marks.json'} (1 entry)", out)
        self.assertTrue((self.root / "state" / "marks.json").exists())

    def test_macos_hint_only_on_macos(self):
        error = PermissionError(1, "Operation not permitted")
        mac = build.unreadable_message(self.downloads, error, platform="darwin")
        self.assertIn("System Settings → Privacy & Security → Files and Folders → OpenCode → Downloads", mac)
        self.assertNotIn("System Settings", build.unreadable_message(self.downloads, error, platform="linux"))
        other = build.unreadable_message(self.downloads, OSError(5, "Input/output error"), platform="darwin")
        self.assertIn("could not be read", other)
        self.assertIn("into the GrantLattice folder", other)


# ---------------------------------------------------------------- 4. grants.csv locked by Excel
class LockedFileTests(TempProject):
    def setUp(self):
        super().setUp()
        delay = patch.object(build, "REPLACE_DELAY", 0)
        delay.start()
        self.addCleanup(delay.stop)
        self.real_replace = os.replace

    def test_replace_is_tried_again(self):
        target = self.root / "x.txt"
        target.write_text("old", encoding="utf-8")
        calls = []

        def flaky(src, dst):
            calls.append(dst)
            if len(calls) < 3:
                raise PermissionError(13, "The process cannot access the file")
            return self.real_replace(src, dst)
        with patch.object(build.os, "replace", side_effect=flaky):
            build.atomic_write(target, "new")
        self.assertEqual(target.read_text(encoding="utf-8"), "new")
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.leftovers(), [])

    def test_a_file_that_stays_locked_keeps_the_old_content(self):
        target = self.root / "x.txt"
        target.write_text("old", encoding="utf-8")
        with patch.object(build.os, "replace", side_effect=PermissionError(13, "locked")) as replace:
            with self.assertRaises(PermissionError):
                build.atomic_write(target, "new")
        self.assertEqual(replace.call_count, build.REPLACE_TRIES)
        self.assertEqual(target.read_text(encoding="utf-8"), "old")
        self.assertEqual(self.leftovers(), [])

    def test_build_writes_the_dashboard_and_skips_a_locked_csv(self):
        self.write_data([record()])
        (self.root / "grants.csv").write_text("old csv", encoding="utf-8")

        def locked(src, dst):
            if Path(dst).name == "grants.csv":
                raise PermissionError(13, "The process cannot access the file")
            return self.real_replace(src, dst)
        with patch.object(build.os, "replace", side_effect=locked):
            out, _ = self.build()  # no exception: the weekly scan goes on
        self.assertIn("grants.csv is open in another program (Excel?)", out)
        self.assertIn("Close it and write 'Rebuild the dashboard.' The dashboard is up to date.", out)
        self.assertIn("1 listing; 1 with a known deadline", out)
        self.assertIn("Example Foundation", (self.root / "dashboard.html").read_text(encoding="utf-8"))
        self.assertEqual((self.root / "grants.csv").read_text(encoding="utf-8"), "old csv")
        self.assertEqual(self.leftovers(), [])

    def test_other_locked_files_still_stop_the_build(self):
        self.write_data([record()])

        def locked(src, dst):
            if Path(dst).name == "dashboard.html":
                raise PermissionError(13, "locked")
            return self.real_replace(src, dst)
        with patch.object(build.os, "replace", side_effect=locked), self.assertRaises(PermissionError):
            self.build()
        self.assertFalse((self.root / "grants.csv").exists())  # the dashboard is written first
        self.assertEqual(self.leftovers(), [])


# ---------------------------------------------------------------- 9. files that are not UTF-8
class EncodingTests(TempProject):
    SETTINGS = ("- **Research fields:** Biokemi og molekylærbiologi\n- **Notice (days):** 45\n"
                "- **Planned stay:** (not specified)\n")

    def test_read_user_text(self):
        f = self.root / "x.md"
        err = io.StringIO()
        with patch.object(build, "ROOT", self.root), contextlib.redirect_stderr(err):
            f.write_bytes("æøå".encode("utf-8"))
            self.assertEqual(build.read_user_text(f), "æøå")
            f.write_bytes(b"\xef\xbb\xbf" + "æøå".encode("utf-8"))
            self.assertEqual(build.read_user_text(f), "æøå")  # the BOM is removed
            self.assertEqual(err.getvalue(), "")
            f.write_bytes("æøå – €".encode("cp1252"))
            self.assertEqual(build.read_user_text(f), "æøå – €")
            self.assertEqual(build.read_user_text(f), "æøå – €")
            f.write_bytes(b"a\x81b")  # not a cp1252 character either: replaced, no crash
            self.assertEqual(build.read_user_text(f), "a\ufffdb")
        self.assertEqual(err.getvalue(), "WARNING: x.md is not saved as UTF-8. Save it as UTF-8.\n")  # once per file

    def test_cp1252_settings_work_in_build_validate_and_report(self):
        (self.root / "settings.md").write_bytes(self.SETTINGS.encode("cp1252"))
        self.write_data([record()])
        err = io.StringIO()
        with patch.object(build, "ROOT", self.root), contextlib.redirect_stderr(err):
            s = build.settings()
            warnings = validate.check_settings(self.root)
        self.assertEqual(s["Research fields"], "Biokemi og molekylærbiologi")
        self.assertEqual(build.notice_days(s), 45)
        self.assertIn("WARNING: settings.md is not saved as UTF-8. Save it as UTF-8.", err.getvalue())
        self.assertFalse([w for w in warnings if "cannot be read" in w], warnings)
        out, _ = self.build()
        self.assertIn("1 listing;", out)
        self.assertIn("Biokemi og molekylærbiologi", (self.root / "dashboard.html").read_text(encoding="utf-8"))
        # report.py reads the same settings (the report title has the research fields).
        self.assertIn("weekly report (Biokemi og molekylærbiologi)", self.run_report())

    def test_bom_data_file_validates_and_builds(self):
        self.write_data([record()], encoding="utf-8-sig")
        self.assertTrue((self.root / "data" / "a.json").read_bytes().startswith(b"\xef\xbb\xbf"))
        errors, _ = validate.validate(self.root)
        self.assertEqual(errors, [])
        self.assertEqual(validate.group_sizes(self.root), {"a.json": 1})
        out, err = self.build()
        self.assertIn("1 listing;", out)
        self.assertNotIn("not saved as UTF-8", err)

    def test_bom_marks_file_imports(self):
        f = self.root / "grantlattice-marks.json"
        f.write_text(marks_file(), encoding="utf-8-sig")
        self.assertEqual(list(build.read_marks(f)), ["example foundation|visit"])


# ---------------------------------------------------------------- 16, 22. the command line and ROOT
class CommandLineTests(unittest.TestCase):
    """Run build.py as a process in a temporary copy (with a space and ø in the folder name)."""

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name) / "Grant Lattice ø"
        (self.root / "data").mkdir(parents=True)
        for path in ROOT.iterdir():
            if path.is_file() and (path.suffix == ".py" or path.name in ("template.html", "VERSION")):
                shutil.copy2(path, self.root / path.name)
        (self.root / "settings.md").write_text("- **Notice (days):** 30\n", encoding="utf-8")
        self.downloads = Path(temp.name) / "Downloads"
        self.downloads.mkdir()

    def run_script(self, *args, script="build.py"):
        # No colours in the argparse help (Python 3.14 and newer), so the text can be compared.
        env = dict(os.environ, PYTHONIOENCODING="utf-8", GRANTLATTICE_DOWNLOADS=str(self.downloads),
                   PYTHON_COLORS="0", NO_COLOR="1")
        for name in ("PYTHONPATH", "FORCE_COLOR"):
            env.pop(name, None)
        return subprocess.run([sys.executable, script, *args], cwd=str(self.root), env=env, stdin=subprocess.DEVNULL,
                              stdout=subprocess.PIPE, stderr=subprocess.PIPE, encoding="utf-8", errors="replace",
                              timeout=120)

    def test_help_prints_the_usage_and_does_not_build(self):
        proc = self.run_script("--help")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("usage: build.py [-h] [--import-marks [PATH]]", proc.stdout)
        self.assertFalse((self.root / "dashboard.html").exists())
        self.assertFalse((self.root / "grants.csv").exists())

    def test_unknown_argument_exits_with_2(self):
        for args in (["--bogus"], ["extra"], ["--import-marks", "a.json", "b.json"]):
            with self.subTest(args=args):
                proc = self.run_script(*args)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("unrecognized arguments", proc.stderr)
                self.assertFalse((self.root / "dashboard.html").exists())

    def test_shortened_option_exits_with_2(self):
        # Only the full option name works, like in validate.py, report.py and check_links.py.
        for args in (["--import"], ["--imp"], ["--import=a.json"]):
            with self.subTest(args=args):
                proc = self.run_script(*args)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertFalse((self.root / "dashboard.html").exists())

    def test_messages_name_the_python_command_of_the_system(self):
        # On Windows, python3 is often missing, so messages show the py launcher.
        self.assertEqual(build.PYTHON_CMD, "py" if os.name == "nt" else "python3")
        text = (ROOT / "build.py").read_text(encoding="utf-8")
        self.assertIn("{PYTHON_CMD} build.py --import-marks PATH", text)
        self.assertNotIn("run: python3 build.py", text)

    def test_messages_show_the_full_project_path(self):
        # ROOT is resolved, so a run from the project folder does not show the folder as ".".
        self.assertTrue(build.ROOT.is_absolute())
        self.assertEqual(build.ROOT, Path(build.__file__).resolve().parent)
        proc = self.run_script("--import-marks")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn(f"No saved marks file found in {self.downloads} or {self.root.resolve()}.", proc.stdout)
        self.assertIn("0 listings;", proc.stdout)

    def test_cp1252_settings_and_bom_data_in_a_real_run(self):
        (self.root / "settings.md").write_bytes(EncodingTests.SETTINGS.encode("cp1252"))
        (self.root / "data" / "a.json").write_text(json.dumps([record()]), encoding="utf-8-sig")
        for script in ("validate.py", "build.py", "report.py"):
            with self.subTest(script=script):
                proc = self.run_script(script=script)
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertNotIn("Traceback", proc.stderr)
                # validate.py and build.py both read the file; the warning shows once per run.
                self.assertEqual(proc.stderr.count("settings.md is not saved as UTF-8. Save it as UTF-8."), 1,
                                 proc.stderr)
                self.assertNotIn("a.json", proc.stderr)
        self.assertIn("Biokemi og molekylærbiologi", (self.root / "dashboard.html").read_text(encoding="utf-8"))


# ---------------------------------------------------------------- 18. a rolling deadline before the planned stay
class RollingDeadlineTests(TempProject):
    def setUp(self):
        super().setUp()
        self.today = date.today()  # report.py uses the real date
        # A one-month stay that starts on the 1st of a month 10–40 days from today. The listing asks for the
        # application lead_time_days before the stay, so the last day to apply is 4 days from today.
        d = self.today + timedelta(days=40)
        start = date(d.year, d.month, 1)
        self.lead = (start - self.today).days - 4
        self.due = (self.today + timedelta(days=4)).isoformat()
        self.stay_text = f"USA, {build.MONTHS[start.month - 1].capitalize()} {start.year}"
        (self.root / "settings.md").write_text(f"- **Planned stay:** {self.stay_text}\n- **Notice (days):** 30\n",
                                               encoding="utf-8")
        rolling = dict(deadline=None, deadline_type="rolling", lead_time_days=self.lead, destination="USA")
        self.rows = [record(foundation="Rolling Society", program="Rolling", **rolling),
                     record(foundation="Japan Society", program="Japan", **{**rolling, "destination": "Japan"}),
                     record(foundation="Open Society", program="Open", deadline=None, deadline_type="rolling",
                            destination="USA"),
                     record(foundation="Fixed Foundation", program="Fixed", deadline="2099-01-15", destination="USA")]
        self.write_data(self.rows)

    def test_due_date(self):
        stay = build.parse_stay(self.stay_text)
        rolling, japan, open_, fixed = self.rows
        self.assertEqual(build.due_date(rolling, stay, self.today), self.due)
        self.assertIsNone(build.due_date(rolling, None, self.today))  # no planned stay
        self.assertIsNone(build.due_date(japan, stay, self.today))    # the destination does not fit the stay
        self.assertIsNone(build.due_date(open_, stay, self.today))    # no lead_time_days
        self.assertEqual(build.due_date(fixed, stay, self.today), "2099-01-15")
        self.assertEqual(build.due_within(self.rows, 30, stay, self.today), [rolling])
        self.assertEqual(build.due_within(self.rows, 3, stay, self.today), [])
        # After the last day to apply, the listing is too late for the stay and has no due date.
        self.assertIsNone(build.due_date(rolling, stay, self.today + timedelta(days=5)))

    def test_dashboard_and_report_show_and_count_the_same_date(self):
        out, _ = self.build(today=self.today)
        data = self.dashboard_rows()
        self.assertEqual(data["Rolling"]["stay_deadline"], self.due)
        self.assertIsNone(data["Rolling"]["deadline"])  # the listing has no deadline of its own
        self.assertEqual(data["Rolling"]["stay_fit"], "fits")
        for program in ("Japan", "Open", "Fixed"):
            self.assertNotIn("stay_deadline", data[program])
        text = self.run_report()
        section = text.split("## Deadlines within 30 days (1)\n")[1].split("\n\n")[0]
        self.assertEqual(section, f"- **{self.due} (rolling, {self.lead} days before the stay)** · Rolling Society – "
                                  "Rolling [Research stay abroad] · 🌍 USA/Canada · DKK 14,920 · https://example.org/")

    def test_dashboard_counts_the_stay_deadline(self):
        # The "Deadline within N days" tile and the "Deadline soon" tab count rows by r._days.
        self.assertIn("const n30=shown.filter(r=>r._days!=null&&r._days<=V).length", TEMPLATE)
        self.assertIn("r._d=D(r.deadline||r.stay_deadline)", TEMPLATE)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_dashboard_js(self):
        i = TEMPLATE.index("// r._d is the date to apply by.")
        block = TEMPLATE[i:TEMPLATE.index("let SHOW_HIDDEN", i)]
        code = r"""
const D=s=>s?new Date(String(s).slice(0,10)+"T00:00:00"):null;const TODAY=D("2027-01-01");
const DATA=[{foundation:"A",program:"Rolling",deadline:null,stay_deadline:"2027-01-05",stay_fit:"fits"},
  {foundation:"B",program:"Passed",deadline:null,stay_deadline:"2026-12-20",stay_fit:"fits"},
  {foundation:"C",program:"Fixed",deadline:"2027-01-20"},{foundation:"E",program:"Open",deadline:null}];
%s
const n30=DATA.filter(r=>r._days!=null&&r._days<=30).length;
console.log(JSON.stringify({rows:DATA.map(r=>[r.program,r._days,r._stay,r.stay_fit||null,r.deadline_note||""]),n30}));
""" % block
        proc = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["rows"], [["Rolling", 4, True, "fits", ""],
                                       ["Passed", None, False, "too_late", ""],  # the viewer's date is later
                                       ["Fixed", 19, False, None, ""],
                                       ["Open", None, False, None, ""]])
        self.assertEqual(out["n30"], 2)


# ---------------------------------------------------------------- 25. whole amounts in grants.csv
class CsvAmountTests(TempProject):
    def test_whole_amounts_are_written_without_decimals(self):
        self.write_data([record(program="Whole"), record(program="Half", amount_max_dkk=1500.5),
                         record(program="Float", amount_max_dkk=2000.0), record(program="None", amount_max_dkk=None)])
        self.build()
        text = (self.root / "grants.csv").read_text(encoding="utf-8-sig")
        self.assertTrue(text.startswith("status;added;deadline;"))  # the separator stays ";"
        rows = {r["program"]: r["amount_max_dkk"] for r in csv.DictReader(io.StringIO(text), delimiter=";")}
        self.assertEqual(rows, {"Whole": "14920", "Half": "1500.5", "Float": "2000", "None": ""})

    def test_csv_cell(self):
        self.assertEqual(repr(build.csv_cell(14920.0)), "14920")
        self.assertEqual(build.csv_cell(1500.5), 1500.5)
        self.assertEqual(build.csv_cell("=1+1"), "'=1+1")
        self.assertIs(build.csv_cell(True), True)
        self.assertIsNone(build.csv_cell(None))


# ---------------------------------------------------------------- 17, 23, 24. the dashboard template
class TemplateTests(unittest.TestCase):
    def test_empty_dashboard_shows_the_first_scan_prompt_on_the_front_page(self):
        first = re.search(r'<section class="empty first" id="first" hidden>(.*?)</section>', TEMPLATE, re.S).group(1)
        self.assertIn("No listings yet", first)
        self.assertIn("<code>Run the weekly scan as described in WEEKLY_SCAN.md.</code>", first)
        # Without listings, JS moves the panel to the front page in place of the number tiles.
        self.assertIn('if(!DATA.length){document.body.classList.add("nodata");const f=$("#first");f.hidden=false;'
                      'document.querySelector(".hero .kgrid").after(f)}', TEMPLATE)
        self.assertIn("body.nodata .kgrid,body.nodata .kslots,body.nodata .hcue{display:none}", TEMPLATE)
        self.assertIn(".hero .hfront .first{pointer-events:auto;", TEMPLATE)
        self.assertIn('<div class="kgrid" aria-hidden="true"></div>', TEMPLATE)

    def test_red_dot_only_when_a_deadline_is_near(self):
        self.assertIn('const K=[[n30,`Deadline within ${V} days`,n30?"var(--red)":"",String(V)],', TEMPLATE)
        # A tile without a colour gets the class "nc", and only tiles without "nc" get the glowing dot.
        self.assertIn('<div class="kpi${c?"":" nc"}"', TEMPLATE)
        self.assertIn('tiles.forEach(k=>{if(!k.classList.contains("nc"))k.insertAdjacentHTML("afterbegin",'
                      '\'<i class="kd" aria-hidden="true"></i>\')', TEMPLATE)

    def test_no_fixed_plural_after_a_number(self):
        self.assertEqual(re.findall(r"\$\{[^{}]*\} (?:listings|deadlines|foundations|entries)\b", TEMPLATE), [])
        self.assertIn('${plural(HIDDEN.length,"listing")} ${one?"does":"do"} not match your search profile', TEMPLATE)

    @unittest.skipUnless(NODE, "node is not installed")
    def test_plural_helper(self):
        line = re.search(r"^const plural=.*$", TEMPLATE, re.M).group(0)
        code = line + '\nconsole.log(JSON.stringify([plural(1,"listing"),plural(0,"listing"),plural(2,"listing"),' \
                      'plural(1,"entry","entries"),plural(3,"entry","entries")]))'
        proc = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertEqual(json.loads(proc.stdout), ["1 listing", "0 listings", "2 listings", "1 entry", "3 entries"])


if __name__ == "__main__":
    unittest.main()
