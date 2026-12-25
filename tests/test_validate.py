"""Tests for the standalone data validator."""

import ast
import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import validate


class ValidateTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "data").mkdir()

    def record(self):
        return {
            "foundation": "Example Foundation",
            "program": "Research visit",
            "category": "Research stay abroad",
            "deadline": "2027-01-15",
            "deadline_note": "Apply before departure.",
            "amount_text": "Up to DKK 5,000.",
            "amount_max_dkk": 5000,
            "duration": "1 month",
            "destination": "Japan",
            "eligibility": "PhD students",
            "research_field": "Biochemistry",
            "description": "Supports research visits.",
            "link": "https://example.org/program",
            "source_verified": True,
        }

    def write(self, records, name="example.json"):
        (self.root / "data" / name).write_text(
            json.dumps(records), encoding="utf-8"
        )

    def records(self, count):
        return [dict(self.record(), program=f"Research visit {index}")
                for index in range(count)]

    def test_valid_record_and_null_optional_values(self):
        row = self.record()
        row["deadline"] = None
        row["amount_max_dkk"] = None
        self.write([row])
        errors, warnings = validate.validate(self.root)
        self.assertEqual(errors, [])
        # Not a Git repository: no comparison and no warning in local use.
        self.assertEqual(warnings, [])

    def test_rejects_schema_errors_and_duplicate_keys(self):
        first = self.record()
        second = self.record()
        second["program"] = " RESEARCH VISIT "
        second["category"] = "Invalid category"
        second["deadline"] = "15 January 2027"
        second["link"] = "http://example.org/program"
        second["source_verified"] = 1
        second["unexpected"] = True
        self.write([first, second])

        errors, _ = validate.validate(self.root)
        message = "\n".join(errors)
        self.assertIn("unknown field(s): unexpected", message)
        self.assertIn("Invalid category", message)
        self.assertIn("ISO date", message)
        self.assertIn("HTTPS URL", message)
        self.assertIn("must be true or false", message)
        self.assertIn("duplicate foundation+program key", message)

    def test_reports_large_group_size_changes(self):
        warnings = validate.suspicious_group_size_changes(
            {"eu.json": 12, "sdu.json": 1},
            {"eu.json": 22, "sdu.json": 6},
        )
        self.assertEqual(warnings, ["eu.json: group shrank from 22 to 12",
                                    "sdu.json: group shrank from 6 to 1"])
        # Small edits are not reported.
        self.assertEqual(validate.suspicious_group_size_changes(
            {"eu.json": 21, "sdu.json": 5}, {"eu.json": 22, "sdu.json": 6}), [])
        # Growth and new groups are not reported.
        self.assertEqual(validate.suspicious_group_size_changes(
            {"phd_project.json": 8, "new.json": 5}, {"phd_project.json": 1}), [])

    def test_repo_python_path_text_calls_specify_encoding(self):
        for path in [*ROOT.glob("*.py"), *(ROOT / "tests").glob("*.py")]:
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
                    continue
                if node.func.attr not in ("read_text", "write_text"):
                    continue
                self.assertTrue(
                    any(keyword.arg == "encoding" for keyword in node.keywords),
                    f"{path.name}:{node.lineno} {node.func.attr}() needs encoding=",
                )

    def test_empty_installation_is_valid(self):
        self.assertEqual(validate.validate(self.root), ([], []))
        (self.root / "data").rmdir()
        self.assertEqual(validate.validate(self.root), ([], []))

    def test_backup_and_shrink_warning(self):
        self.write(self.records(12), "group.json")
        self.write(self.records(5), "gone.json")
        self.assertEqual(validate.backup(self.root), 17)
        self.assertEqual(validate.validate(self.root)[1], [])
        self.write(self.records(4), "group.json")
        (self.root / "data" / "gone.json").unlink()
        self.write(self.records(9), "new.json")
        _, warnings = validate.validate(self.root)
        self.assertEqual(warnings, ["data/gone.json: group file was deleted (had 5 listings)",
                                    "group.json: group shrank from 12 to 4"])
        # A new backup replaces the old one completely.
        validate.backup(self.root)
        self.assertEqual(validate.validate(self.root)[1], [])
        self.assertFalse((self.root / "state" / "previous" / "data" / "gone.json").exists())


if __name__ == "__main__":
    unittest.main()
