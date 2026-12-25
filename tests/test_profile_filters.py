"""Check the profile display filters: hide_reason(), settings parsing, report line and template use."""
import contextlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import build
import report

SETTINGS = """- **Grant types:** Research stay abroad, Conference/travel, Course/summer school, PhD scholarship, Project costs, Other
- **Destinations:** worldwide
- **Internal university funds:** yes
- **Grants that require membership (for example, in a society):** yes
- **Minimum amount:** none

## Foundation groups (yes/no)

- **dk_major** (major Danish foundations: Knud Højgaard and others): yes
- **eu** (Erasmus+ and others): no

## Foundations to always include

- (none)

## Foundations to exclude

- (none)

## Schedule

- **Scan day:** Monday
"""


def row(**kw):
    r = {"foundation": "Example Foundation", "program": "P", "category": "Research stay abroad", "source_file": "dk_major",
         "amount_max_dkk": 5000, "eligibility": "PhD students", "destination": "Japan", "region": "Japan"}
    r.update(kw)
    return r


def prof(text=SETTINGS, **replace):
    for old, new in replace.items():
        key = old.replace("_", " ")
        text = "\n".join(f"- **{key}:** {new}" if l.startswith(f"- **{key}") else l for l in text.split("\n"))
    with tempfile.TemporaryDirectory() as d:
        (Path(d) / "settings.local.md").write_text(text, encoding="utf-8")
        with patch.object(build, "ROOT", Path(d)):
            return build.profile_filters()


class ProfileFilterTests(unittest.TestCase):
    def test_default_hides_only_group_off(self):
        p = prof()
        self.assertIsNone(build.hide_reason(row(), p))
        self.assertEqual(build.hide_reason(row(source_file="eu"), p), "group off: eu")

    def test_parsing_none_lists_and_lists(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "settings.local.md").write_text(SETTINGS, encoding="utf-8")
            with patch.object(build, "ROOT", Path(d)):
                s = build.settings()
        self.assertEqual((s["_include"], s["_exclude"]), ([], []))
        self.assertEqual(s["_groups"], {"dk_major": True, "eu": False})
        text = SETTINGS.replace("exclude\n\n- (none)", "exclude\n\n- Bad Fund\n- Other Fund")
        p = prof(text)
        self.assertEqual(p["exclude"], ["bad fund", "other fund"])
        self.assertEqual(build.hide_reason(row(foundation="The Bad Fund Denmark"), p), "excluded foundation")
        self.assertIsNone(build.hide_reason(row(foundation="Good"), p))

    def test_grant_type_and_always_include(self):
        text = SETTINGS.replace("Research stay abroad, ", "")
        self.assertEqual(build.hide_reason(row(), prof(text)), "grant type: Research stay abroad")
        text = text.replace("include\n\n- (none)", "include\n\n- example").replace("exclude\n\n- (none)", "exclude\n\n- Example Foundation")
        p = prof(text)
        self.assertIsNone(build.hide_reason(row(source_file="eu"), p))

    def test_internal_university_funds(self):
        p = prof(Internal_university_funds="no")
        self.assertEqual(build.hide_reason(row(source_file="sdu"), p), "group off: sdu")
        self.assertIsNone(build.hide_reason(row(), p))

    def test_minimum_amount_parsing(self):
        for text, value in (("none", None), ("DKK 10,000", 10000), ("10000", 10000), ("10.000 kr", 10000), ("DKK 5 000", 5000), ("", None)):
            self.assertEqual(build.min_amount(text), value, text)
        p = prof(Minimum_amount="DKK 10,000")
        self.assertEqual(build.hide_reason(row(), p), "below minimum amount")
        self.assertIsNone(build.hide_reason(row(amount_max_dkk=None), p))
        self.assertIsNone(build.hide_reason(row(amount_max_dkk=20000), p))

    def test_membership(self):
        self.assertIsNone(build.hide_reason(row(eligibility="Members only"), prof()))
        p = prof(SETTINGS.replace("(for example, in a society):** yes", ":** no"))
        self.assertEqual(build.hide_reason(row(eligibility="Must be a member of EMBO"), p), "requires membership")
        self.assertIsNone(build.hide_reason(row(eligibility="PhD students"), p))

    def test_destinations(self):
        p = prof(Destinations="USA and Canada")
        self.assertEqual(build.hide_reason(row(), p), "destination: Japan")
        for reg in ("USA/Canada", "Worldwide", "Unspecified", "Europe"):
            self.assertEqual(build.hide_reason(row(region=reg), p), "destination: Europe" if reg == "Europe" else None)
        p = prof(Destinations="Germany, Denmark")
        self.assertIsNone(build.hide_reason(row(region="Europe"), p))
        self.assertIsNone(build.hide_reason(row(region="Nordic countries"), p))
        self.assertEqual(build.hide_reason(row(region="USA/Canada"), p), "destination: USA/Canada")
        self.assertIsNone(build.hide_reason(row(), prof(Destinations="all")))
        # "Europe" in the profile covers every European country, not only the listed ones.
        p = prof(Destinations="Germany, Europe")
        for reg in ("United Kingdom", "Switzerland", "France", "Europe", "Germany"):
            self.assertIsNone(build.hide_reason(row(region=reg), p), reg)
        self.assertEqual(build.hide_reason(row(region="USA/Canada"), p), "destination: USA/Canada")
        self.assertEqual(build.hide_reason(row(region="United Kingdom"), prof(Destinations="Germany")), "destination: United Kingdom")

    def test_visible_and_report_line(self):
        rows = [row(source_file="eu", foundation="A", program="a"), row(source_file="eu", foundation="B", program="b"),
                row(category="PhD scholarship", foundation="C", program="c", deadline=None), row(foundation="D", program="d")]
        for r in rows: r.setdefault("deadline", None); r.update(amount_text="", link="")
        text = SETTINGS.replace("Research stay abroad, Conference/travel, Course/summer school, PhD scholarship, ", "Research stay abroad, ")
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "settings.local.md").write_text(text, encoding="utf-8")
            (root / "state").mkdir()
            with patch.object(build, "ROOT", root):
                shown, hidden = build.visible(rows)
            self.assertEqual((len(shown), len(hidden)), (1, 3))
            with patch.object(report, "ROOT", root), patch.object(report, "SNAP", root / "state" / "snapshot.json"), \
                 patch.object(report, "load", return_value=rows), patch.object(report, "notice_days", return_value=30), \
                 patch.object(build, "ROOT", root), patch("sys.argv", ["report.py"]), contextlib.redirect_stdout(io.StringIO()):
                report.main()
            out = (root / "reports" / f"{report.date.today().isoformat()}.md").read_text(encoding="utf-8")
        self.assertIn("3 listings hidden by your profile (group off: eu: 2 · grant type: Other: 1).".replace("Other", "PhD scholarship"), out)

    def test_template_uses_hidden_field(self):
        t = (ROOT / "template.html").read_text(encoding="utf-8")
        self.assertIn("r.hidden", t)
        self.assertNotIn("ACTIVE", t)


if __name__ == "__main__":
    unittest.main()
