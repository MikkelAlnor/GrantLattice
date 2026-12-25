"""Checks that opencode.json lets the unattended weekly scan run without prompts."""

import fnmatch
import json
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ("validate.py", "validate.py --backup", "check_links.py", "report.py", "build.py")


def effect(rules, action, resource):
    """Last matching rule wins. A trailing ' *' also matches the bare command."""
    result = "ask"
    for rule in rules:
        pattern = rule["resource"]
        hit = fnmatch.fnmatchcase(resource, pattern)
        if pattern.endswith(" *") and resource == pattern[:-2]:
            hit = True
        if rule["action"] in (action, "*") and hit:
            result = rule["effect"]
    return result


class OpencodeConfigTests(unittest.TestCase):
    def setUp(self):
        text = (ROOT / "opencode.json").read_text(encoding="utf-8")
        self.config = json.loads(text)
        self.rules = self.config["permissions"]

    def test_schema_and_rule_shape(self):
        self.assertEqual(self.config["$schema"], "https://opencode.ai/config.json")
        for rule in self.rules:
            self.assertEqual(set(rule), {"action", "resource", "effect"})

    def test_allow_only(self):
        for rule in self.rules:
            self.assertEqual(rule["effect"], "allow", rule)

    def test_no_blanket_allow(self):
        for rule in self.rules:
            if rule["action"] in ("shell", "edit", "*"):
                self.assertNotEqual(rule["resource"], "*", rule)
        self.assertEqual(effect(self.rules, "shell", "rm -rf data"), "ask")
        self.assertEqual(effect(self.rules, "shell", "git push origin main"), "ask")
        self.assertEqual(effect(self.rules, "edit", "build.py"), "ask")

    def test_no_external_directory_rule(self):
        for rule in self.rules:
            self.assertNotEqual(rule["action"], "external_directory")

    def test_scan_scripts_allowed(self):
        for py in ("python3", "python", "py"):
            for script in SCRIPTS:
                self.assertEqual(effect(self.rules, "shell", f"{py} {script}"), "allow", script)

    def test_other_scripts_not_allowed(self):
        self.assertEqual(effect(self.rules, "shell", "python3 evil.py"), "ask")

    def test_web_edit_and_subagent_allowed(self):
        for action, resource in (
            ("webfetch", "https://example.org/grants"),
            ("websearch", "travel grants"),
            ("edit", "data/foo.json"),
            ("edit", "settings.local.md"),
            ("subagent", "general"),
        ):
            self.assertEqual(effect(self.rules, action, resource), "allow", action)


if __name__ == "__main__":
    unittest.main()
