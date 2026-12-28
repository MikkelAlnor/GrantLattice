"""Check python3 build.py --import-marks: finding the file, validation, merge rules and the backup."""
import contextlib
from datetime import date
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build


def entry(mark, updated, note=""):
    return {"mark": mark, "note": note, "updated": updated}


def marks_file(**entries):
    """Listing keys are 'foundation|program'. The tests name each entry by its foundation part."""
    return {"version": 1, "exported": "2027-01-01", "marks": {f"{k}|p": e for k, e in entries.items()}}


class ImportMarksTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name) / "project"
        self.downloads = Path(self.temp.name) / "Downloads"
        for d in (self.root / "data", self.root / "state", self.downloads):
            d.mkdir(parents=True)
        shutil.copy(ROOT / "template.html", self.root)
        (self.root / "settings.md").write_text("- **Notice (days):** 60\n", encoding="utf-8")
        self.target = self.root / "state" / "marks.json"
        self.backup = self.root / "state" / "marks.backup.json"

    def write(self, path, data, mtime=None):
        path.write_text(data if isinstance(data, str) else json.dumps(data), encoding="utf-8")
        if mtime is not None:
            os.utime(path, (mtime, mtime))
        return path

    def run_build(self, *args):
        out = io.StringIO()
        with patch.object(build, "ROOT", self.root), patch.object(build, "TODAY", date(2027, 1, 10)), \
                patch.dict(os.environ, {"GRANTLATTICE_DOWNLOADS": str(self.downloads)}), \
                contextlib.redirect_stdout(out):
            build.main(list(args))
        return out.getvalue()

    def saved(self):
        marks = json.loads(self.target.read_text(encoding="utf-8"))["marks"]
        return {k.split("|", 1)[0]: e for k, e in marks.items()}

    def test_merge_rules_newer_wins_and_ties_go_to_the_import(self):
        old = {"a": entry("interested", "2027-01-05"), "b": entry("applied", "2027-01-05"),
               "c": entry("skip", "2027-01-05"), "d": entry("skip", "2027-01-05"), "only-old": entry("skip", "2027-01-01")}
        new = {"a": entry("applied", "2027-01-06"),        # newer: updated
               "b": entry("skip", "2027-01-04"),           # older: local entry stays
               "c": entry(None, "2027-01-05", "Same day"),  # tie: the import wins
               "d": entry("skip", "2027-01-05"),           # identical: unchanged
               "e": entry("interested", "2027-01-02")}     # new key: added
        merged, added, updated, unchanged = build.merge_marks(old, new)
        self.assertEqual((added, updated, unchanged), (1, 2, 2))
        self.assertEqual(merged["a"]["mark"], "applied")
        self.assertEqual(merged["b"]["mark"], "applied")
        self.assertEqual(merged["c"], entry(None, "2027-01-05", "Same day"))
        self.assertEqual(merged["e"]["mark"], "interested")
        self.assertIn("only-old", merged)

    def test_import_from_downloads_merges_and_makes_a_backup(self):
        self.write(self.target, marks_file(a=entry("interested", "2027-01-05"), b=entry("skip", "2027-01-05")))
        old_text = self.target.read_text(encoding="utf-8")
        f = self.write(self.downloads / "grantlattice-marks.json",
                       marks_file(a=entry("applied", "2027-01-08"), b=entry("skip", "2027-01-05"),
                                  c=entry("interested", "2027-01-08", "Ask Eva")))
        out = self.run_build("--import-marks")
        self.assertIn(f"Marks file: {f}", out)
        self.assertIn("1 entry added, 1 updated, 1 unchanged.", out)
        self.assertIn("listings;", out)  # The build continues.
        self.assertTrue((self.root / "dashboard.html").exists())
        self.assertEqual(self.backup.read_text(encoding="utf-8"), old_text)
        marks = self.saved()
        self.assertEqual(marks["a"]["mark"], "applied")
        self.assertEqual(marks["c"]["note"], "Ask Eva")
        self.assertIn('"saved_marks"', (self.root / "dashboard.html").read_text(encoding="utf-8"))

    def test_first_import_without_marks_json_has_no_backup(self):
        self.write(self.downloads / "grantlattice-marks.json", marks_file(a=entry("interested", "2027-01-05")))
        out = self.run_build("--import-marks")
        self.assertIn("1 entry added, 0 updated, 0 unchanged.", out)
        self.assertEqual(list(self.saved()), ["a"])
        self.assertFalse(self.backup.exists())

    def test_nothing_new_changes_nothing(self):
        data = marks_file(a=entry("interested", "2027-01-05"))
        self.write(self.target, data)
        self.write(self.downloads / "grantlattice-marks.json", data)
        out = self.run_build("--import-marks")
        self.assertIn("0 entries added, 0 updated, 1 unchanged.", out)
        self.assertIn("state/marks.json did not change.", out)
        self.assertFalse(self.backup.exists())

    def test_explicit_path(self):
        f = self.write(Path(self.temp.name) / "my marks.json", marks_file(a=entry("applied", "2027-01-05")))
        self.write(self.downloads / "grantlattice-marks.json", marks_file(b=entry("skip", "2027-01-05")))
        out = self.run_build("--import-marks", str(f))
        self.assertIn(f"Marks file: {f}", out)
        self.assertEqual(list(self.saved()), ["a"])
        self.run_build(f"--import-marks={self.downloads / 'grantlattice-marks.json'}")
        self.assertEqual(sorted(self.saved()), ["a", "b"])

    def test_missing_explicit_path_changes_nothing(self):
        out = self.run_build("--import-marks", str(self.downloads / "nothing.json"))
        self.assertIn("does not exist. No marks were imported.", out)
        self.assertFalse(self.target.exists())
        self.assertIn("listings;", out)

    def test_no_file_found_is_not_an_error(self):
        out = self.run_build("--import-marks")
        self.assertIn(f"No saved marks file found in {self.downloads} or {self.root}.", out)
        # The message names the other ways: the GrantLattice folder and an explicit path.
        self.assertIn(f"put it in the GrantLattice folder, or run: {build.PYTHON_CMD} build.py --import-marks PATH", out)
        self.assertFalse(self.target.exists())
        self.assertIn("listings;", out)

    def test_invalid_file_prints_a_warning_and_changes_nothing(self):
        good = marks_file(a=entry("interested", "2027-01-05"))
        self.write(self.target, good)
        before = self.target.read_text(encoding="utf-8")
        for bad in ("not json", "[]", json.dumps({"version": 2, "marks": {}}), json.dumps({"version": 1, "marks": []}),
                    json.dumps(marks_file(x=entry("maybe", "2027-01-08"))),
                    json.dumps(marks_file(x=entry("skip", "yesterday"))),
                    json.dumps(marks_file(x={"mark": "skip", "note": 5, "updated": "2027-01-08"}))):
            with self.subTest(bad=bad):
                self.write(self.downloads / "grantlattice-marks.json", bad)
                out = self.run_build("--import-marks")
                self.assertIn("is not a valid marks file", out)
                self.assertIn("No marks were imported.", out)
                self.assertEqual(self.target.read_text(encoding="utf-8"), before)
                self.assertFalse(self.backup.exists())

    def test_newest_file_wins_across_name_variants_and_folders(self):
        names = ["grantlattice-marks.json", "grantlattice-marks (1).json", "grantlattice-marks(2).json",
                 "grantlattice-marks-3.json"]
        for i, name in enumerate(names):
            self.write(self.downloads / name, marks_file(**{name: entry("skip", "2027-01-05")}), mtime=1_700_000_000 + i)
        self.write(self.downloads / "other-marks.json", marks_file(), mtime=1_710_000_000)  # Wrong name: ignored.
        with patch.object(build, "ROOT", self.root), \
                patch.dict(os.environ, {"GRANTLATTICE_DOWNLOADS": str(self.downloads)}):
            self.assertEqual(build.find_marks_file(), self.downloads / "grantlattice-marks-3.json")
            # A newer file in the project folder wins.
            in_project = self.write(self.root / "grantlattice-marks.json", marks_file(), mtime=1_700_000_100)
            self.assertEqual(build.find_marks_file(), in_project)

    def test_downloads_folder_default_and_override(self):
        with patch.dict(os.environ, {}, clear=False):
            os.environ.pop("GRANTLATTICE_DOWNLOADS", None)
            # macOS has no system setting for the folder (tests/test_cross_platform_build.py checks Windows and Linux).
            self.assertEqual(build.downloads_folder(platform="darwin"), Path.home() / "Downloads")
        with patch.dict(os.environ, {"GRANTLATTICE_DOWNLOADS": str(self.downloads)}):
            self.assertEqual(build.downloads_folder(), self.downloads)

    def test_argument_parsing(self):
        self.assertEqual(build.import_marks_arg([]), (False, None))
        self.assertEqual(build.import_marks_arg(["--import-marks"]), (True, None))
        self.assertEqual(build.import_marks_arg(["--import-marks", "x.json"]), (True, Path("x.json")))
        self.assertEqual(build.import_marks_arg(["--import-marks=x.json"]), (True, Path("x.json")))
        # An unknown argument stops with exit code 2 (argparse), before anything is built.
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as ctx:
            build.import_marks_arg(["--import-marks", "--other"])
        self.assertEqual(ctx.exception.code, 2)

    def test_build_without_the_option_does_not_import(self):
        self.write(self.downloads / "grantlattice-marks.json", marks_file(a=entry("interested", "2027-01-05")))
        out = self.run_build()
        self.assertNotIn("Marks file", out)
        self.assertFalse(self.target.exists())

    def test_saved_marks_uses_the_same_validation(self):
        self.write(self.target, marks_file(x=entry("maybe", "2027-01-08")))
        with patch.object(build, "ROOT", self.root), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(build.saved_marks(), {})
        self.assertIn("invalid entry: x", out.getvalue())
        with self.assertRaises(ValueError):
            build.read_marks(self.target)


if __name__ == "__main__":
    unittest.main()
