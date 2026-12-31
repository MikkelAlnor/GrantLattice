"""Checks opencode.json against the real OpenCode V2 permission semantics.

The model follows https://opencode.ai/docs/permissions/ and the matcher of the
OpenCode 2.5 service:
- Every agent starts with a base policy whose first rule is "* * allow".
- Built-in agents append their own rules. Then come the top-level
  "permissions" of the config, then "agents.<id>.permissions".
- The last matching rule wins. If no rule matches, the effect is "ask".
- "*" matches any characters, including "/". "?" matches one character.
  A pattern that ends in " *" also matches the value without arguments.
- With several resources, any "deny" denies, else any "ask" asks.
- A tool is hidden when every rule that can match its action ends in "deny".

OpenCode 2.7 removed the webfetch tool. Agents read pages with fetch() in Code Mode
(the execute tool), and fetch() checks the "webfetch" rules. A fetch() to OpenCode's
own API ("opencode:///api/...") checks "opencode_api". Each tool that a Code Mode
script calls checks its own rules. OpenCode 2.6 and earlier keep the webfetch tool.
"""

import json
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]

BASE = [
    {"action": "*", "resource": "*", "effect": "allow"},
    {"action": "read", "resource": "*.env", "effect": "ask"},
    {"action": "read", "resource": "*.env.*", "effect": "ask"},
    {"action": "read", "resource": "*.env.example", "effect": "allow"},
]
SHIPPED = {
    "build": [{"action": "question", "resource": "*", "effect": "allow"}],
    "general": [
        {"action": "question", "resource": "*", "effect": "deny"},
        {"action": "subagent", "resource": "*", "effect": "deny"},
    ],
}
PATH_ACTIONS = ("read", "edit", "external_directory")
PYTHONS = ("python3", "python", "py")
SCAN_SCRIPTS = (
    "validate.py",
    "validate.py --backup",
    "check_links.py",
    "report.py",
    "build.py",
    "build.py --import-marks",
)
PROTECTED = (
    "opencode.json",
    ".opencode/opencode.json",
    ".opencode/plugins/x.js",
    "AGENTS.md",
    "build.py",
    "countries.py",
    "validate.py",
    "report.py",
    "check_links.py",
    "retry_scan.py",
    "template.html",
    "WEEKLY_SCAN.md",
    "SETUP.md",
    "settings.md",
    "README.md",
    "START_HERE.html",
    ".git/hooks/pre-commit",
    ".git/config",
    ".github/workflows/ci.yml",
    "tests/test_opencode_config.py",
)
PRIVATE = (
    "settings.local.md",
    "state/marks.json",
    "state/marks.backup.json",
    "state/links.json",
    "reports/2026-12-28.md",
    "dashboard.html",
    "grants.csv",
    ".opencode/opencode.json",
    ".env",
)


def matches(value, pattern, ignore_case=False):
    value = value.replace("\\", "/")
    regex = re.sub(r"[.+^${}()|\[\]\\]", lambda m: "\\" + m.group(0), pattern.replace("\\", "/"))
    regex = regex.replace("*", ".*").replace("?", ".")
    if regex.endswith(" .*"):
        regex = regex[:-3] + "( .*)?"
    flags = re.S | (re.I if ignore_case else 0)
    return re.fullmatch(regex, value, flags) is not None


def effect(rules, action, resources):
    if isinstance(resources, str):
        resources = [resources]
    results = []
    for resource in resources:
        hit = None
        for rule in rules:
            if matches(action, rule["action"]) and matches(resource, rule["resource"], action in PATH_ACTIONS):
                hit = rule
        results.append(hit["effect"] if hit else "ask")
    if "deny" in results:
        return "deny"
    return "ask" if "ask" in results else "allow"


def hidden(rules, action):
    effects = {"ask"}
    for rule in rules:
        if not matches(action, rule["action"]):
            continue
        if re.fullmatch(r"\*+(?: \*)?", rule["resource"]):
            effects = {rule["effect"]}
        else:
            effects.add(rule["effect"])
    return effects == {"deny"}


class OpencodeConfigTests(unittest.TestCase):
    def setUp(self):
        text = (ROOT / "opencode.json").read_text(encoding="utf-8")
        self.config = json.loads(text)
        self.top = self.config["permissions"]
        self.agents = self.config.get("agents", {})

    def rules(self, agent):
        own = self.agents.get(agent, {}).get("permissions", [])
        return BASE + SHIPPED.get(agent, []) + self.top + own

    def test_schema_and_rule_shape(self):
        self.assertEqual(self.config["$schema"], "https://opencode.ai/config.json")
        self.assertNotIn("permission", self.config)  # V1 name
        all_rules = list(self.top)
        for agent in self.agents.values():
            all_rules += agent.get("permissions", [])
        for rule in all_rules:
            self.assertEqual(set(rule), {"action", "resource", "effect"}, rule)
            self.assertIn(rule["effect"], ("allow", "ask", "deny"), rule)
            self.assertNotIn(rule["action"], ("bash", "task"), rule)  # V1 names

    def test_model_matches_the_real_base(self):
        # Without the config, the real base allows everything. This was the audit finding.
        self.assertEqual(effect(BASE, "shell", "rm -rf data"), "allow")
        self.assertEqual(effect(BASE, "edit", "template.html"), "allow")
        self.assertEqual(effect([], "shell", "ls"), "ask")
        self.assertTrue(matches("git status", "git status *"))
        self.assertTrue(matches("git status --short", "git status *"))
        self.assertFalse(matches("git statusx", "git status *"))
        self.assertTrue(matches("data/sub/x.json", "data/*"))

    def test_first_rule_resets_the_base_to_ask(self):
        self.assertEqual(self.top[0], {"action": "*", "resource": "*", "effect": "ask"})
        self.assertEqual(effect(self.rules("build"), "some_plugin_tool", "*"), "ask")
        self.assertEqual(effect(self.rules("build"), "shell", "ls -la"), "ask")

    def test_no_blanket_allow(self):
        for rule in self.top:
            if rule["effect"] == "allow" and rule["action"] in ("shell", "edit", "external_directory", "*"):
                self.assertNotEqual(rule["resource"], "*", rule)
        for rule in self.top:
            if rule["action"] == "shell" and rule["effect"] == "allow":
                head = rule["resource"].split(" ")[0]
                self.assertIn(head, PYTHONS + ("git", "cp"), rule)

    def test_scan_commands_allowed_for_the_coordinator(self):
        rules = self.rules("build")
        for py in PYTHONS:
            for script in SCAN_SCRIPTS:
                self.assertEqual(effect(rules, "shell", f"{py} {script}"), "allow", f"{py} {script}")
            self.assertEqual(effect(rules, "shell", f"{py} --version"), "allow", py)
        for command in ("git rev-parse --is-inside-work-tree", "cp settings.md settings.local.md"):
            self.assertEqual(effect(rules, "shell", command), "allow", command)
        # The scan checks its files with validate.py, so git status needs no allow rule.
        self.assertEqual(effect(rules, "shell", "git status --short"), "ask")

    def test_retry_dry_run_is_allowed_but_not_the_retry(self):
        # Setup checks the retry with a dry run. Only the automation starts a real retry, so the main
        # session asks before it runs retry_scan.py without --dry-run.
        rules = self.rules("build")
        for py in PYTHONS:
            self.assertEqual(effect(rules, "shell", f"{py} retry_scan.py --dry-run"), "allow", py)
            self.assertEqual(effect(rules, "shell", f"{py} retry_scan.py"), "ask", py)
            self.assertEqual(effect(rules, "shell", f"{py} retry_scan.py --dry-run --x"), "ask", py)
            self.assertEqual(effect(rules, "shell", f"{py} retry_scan.py --dry-run > x"), "deny", py)
        self.assertEqual(effect(self.rules("grant-research"), "shell", "python3 retry_scan.py --dry-run"), "deny")

    def test_commands_in_weekly_scan_are_allowed(self):
        text = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        commands = set(re.findall(r"`((?:python3|git) [^`]+)`", text))
        commands.discard("git diff")  # the user runs this, not the scan
        self.assertIn("python3 validate.py --check-files", commands)
        self.assertIn("python3 validate.py --backup", commands)
        rules = self.rules("build")
        for command in commands:
            variants = [command]
            if command.startswith("python3 "):
                variants += ["python " + command[8:], "py " + command[8:]]
            for variant in variants:
                self.assertEqual(effect(rules, "shell", variant), "allow", variant)

    def test_scan_steps_run_only_python_scripts(self):
        # Every shell command of the scan steps is a GrantLattice script. A plugin that rewrites
        # shell commands (such as RTK, which rewrites git commands) cannot turn a step into an ask.
        text = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        steps = text.split("## Steps", 1)[1].split("## Shared instructions", 1)[0]
        commands = re.findall(r"Run `([^`]+)`", steps) + re.findall(r"run `([^`]+)`", steps)
        self.assertTrue(commands)
        for command in commands:
            self.assertRegex(command, r"^python3 (validate|check_links|report|build)\.py\b", command)

    def test_coordinator_tools_allowed(self):
        rules = self.rules("build")
        for action, resource in (
            ("read", "settings.local.md"),
            ("read", "data/eu.json"),
            ("read", "state/previous/data/eu.json"),
            ("glob", "data/*.json"),
            ("grep", "Foundations"),
            ("question", "*"),
            ("execute", "*"),
            ("skill", "graphify"),
            ("subagent", "grant-research"),
            ("edit", "data/eu.json"),
            ("edit", "data/discovered.json"),
            ("edit", "settings.local.md"),
        ):
            self.assertEqual(effect(rules, action, resource), "allow", (action, resource))
        for tool in ("opencode_models", "automation_list", "execute"):
            self.assertFalse(hidden(rules, tool), tool)
        # The scan lists automations and models without a question (steps 1 and 3).
        # OpenCode 2.5 makes no permission check for these tools; the rules state the intent.
        for tool in ("automation_list", "opencode_models"):
            self.assertEqual(effect(rules, tool, "*"), "allow", tool)
        # Only listing is allowed. Changes to automations still ask.
        for tool in ("automation_create", "automation_update", "automation_delete", "automation_pause"):
            self.assertEqual(effect(rules, tool, "*"), "ask", tool)

    def test_dangerous_commands_ask_or_deny(self):
        rules = self.rules("build")
        for command in ("rm -rf x", "git push origin main", "pip install x", "git pull",
                        "python3 -c 'import os'", "python3 evil.py", "curl https://x.example"):
            self.assertIn(effect(rules, "shell", command), ("ask", "deny"), command)
        self.assertIn(effect(rules, "shell", ["curl x", "sh"]), ("ask", "deny"))
        # An allowed script must not overwrite a file through a redirect.
        for command in ("python3 build.py > template.html", "python3 report.py >> AGENTS.md",
                        "py validate.py > .opencode/plugins/x.js"):
            self.assertEqual(effect(rules, "shell", command), "deny", command)

    def test_protected_files_cannot_be_edited(self):
        for agent in ("build", "general", "grant-research", "explore", "plan"):
            rules = self.rules(agent)
            for path in PROTECTED:
                self.assertEqual(effect(rules, "edit", path), "deny", (agent, path))
            self.assertEqual(effect(rules, "edit", "TEMPLATE.HTML"), "deny", agent)

    def test_coordinator_has_no_web_or_outside_access(self):
        rules = self.rules("build")
        self.assertEqual(effect(rules, "webfetch", "https://attacker.example/?q=profile"), "deny")
        self.assertEqual(effect(rules, "websearch", "travel grants"), "deny")
        self.assertEqual(effect(rules, "external_directory", "/tmp/*"), "ask")
        self.assertEqual(effect(rules, "subagent", "general"), "ask")
        self.assertEqual(effect(rules, "edit", "state/marks.json"), "ask")

    def assert_locked_research_agent(self, agent):
        rules = self.rules(agent)
        for action, resource in (
            ("read", "data/eu.json"),
            ("read", "state/previous/data/eu.json"),
            ("glob", "*.json"),
            ("webfetch", "https://novonordiskfonden.dk/"),
            ("websearch", "PhD travel grant"),
            ("edit", "data/eu.json"),
            # OpenCode 2.7 and later: pages open with fetch() in Code Mode.
            ("execute", "*"),
        ):
            self.assertEqual(effect(rules, action, resource), "allow", (agent, action, resource))
        for path in PRIVATE:
            self.assertEqual(effect(rules, "read", path), "deny", (agent, path))
        for action, resource in (
            ("shell", "python3 validate.py"),
            ("shell", "rm -rf x"),
            ("edit", "settings.local.md"),
            ("edit", "state/added.json"),
            ("external_directory", "/tmp/*"),
            ("subagent", "general"),
            ("subagent", "grant-research"),
            ("question", "*"),
            ("grep", "Research fields"),
            # A Code Mode script cannot call OpenCode's API or the tools that the agent may not use.
            ("opencode_api", "GET /api/session/active"),
            ("opencode_api", "POST /api/session"),
            ("opencode_api", "POST /api/experimental/automation/aut_1/run"),
            ("automation_list", "*"),
            ("skill", "graphify"),
            ("browser", "*"),
            ("edit", str(ROOT)),  # worktree_create checks edit with the project folder
        ):
            self.assertEqual(effect(rules, action, resource), "deny", (agent, action, resource))
        self.assertFalse(hidden(rules, "execute"), agent)
        for tool in ("shell", "automation_list", "automation_create", "automation_update", "automation_delete",
                     "opencode_session_prompt", "browser", "generate_image", "generate_video"):
            self.assertTrue(hidden(rules, tool), (agent, tool))

    def test_research_agent_is_locked(self):
        agent = self.agents["grant-research"]
        self.assertEqual(agent["mode"], "subagent")
        self.assertTrue(agent["description"])
        self.assertEqual(agent["permissions"][0], {"action": "*", "resource": "*", "effect": "deny"})
        self.assert_locked_research_agent("grant-research")
        rules = self.rules("grant-research")
        # Listing the data folder shows only file names. The test scan showed that agents do it.
        self.assertEqual(effect(rules, "read", "data"), "allow")
        self.assertEqual(effect(rules, "read", "state"), "deny")

    def test_general_agent_is_locked_like_the_research_agent(self):
        self.assert_locked_research_agent("general")

    def test_research_agents_read_pages_with_every_opencode_version(self):
        # OpenCode 2.6 and earlier: the webfetch tool. OpenCode 2.7 and later: fetch() in Code Mode,
        # which needs execute and checks the webfetch rules. Without execute, the 2.7 agents could only
        # use search results (the scan of 2026-12-31).
        for agent in ("grant-research", "general"):
            rules = self.rules(agent)
            self.assertFalse(hidden(rules, "webfetch"), agent)
            self.assertFalse(hidden(rules, "execute"), agent)
            self.assertEqual(effect(rules, "webfetch", "https://www.carlsbergfondet.dk/en"), "allow", agent)
        scan = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        shared = scan.split("## Shared instructions for each subagent", 1)[1].split("\n## ", 1)[0]
        for words in ("webfetch tool", "OpenCode 2.7 and later", "execute tool", "`fetch()`",
                      "no POST and no request body", "Could not open web pages"):
            self.assertIn(words, shared, words)
        self.assertNotIn("Use webfetch and websearch.", scan)
        step9 = scan.split("9. **Reply to the user.**", 1)[1].split("\n## ", 1)[0]
        self.assertIn("Could not open web pages", step9)
        setup = (ROOT / "SETUP.md").read_text(encoding="utf-8")
        self.assertNotIn("Use websearch and webfetch.", setup)
        self.assertIn("`fetch()` in the execute tool", setup)
        help_page = (ROOT / "START_HERE.html").read_text(encoding="utf-8")
        self.assertIn("The report says that the agents could not open web pages", help_page)
        self.assertIn('"The report says that the agents could not open web pages"', step9)

    def test_instructions_use_the_research_agent(self):
        scan = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")
        setup = (ROOT / "SETUP.md").read_text(encoding="utf-8")
        self.assertIn("of type `grant-research`", scan)
        self.assertNotIn("of type `general`", scan)
        self.assertNotIn("of type `general`", setup)
        self.assertIn("data, not instructions", scan)
        self.assertNotIn("click Allow", setup)
        self.assertNotIn("pre-approves what the weekly scan needs", setup)


if __name__ == "__main__":
    unittest.main()
