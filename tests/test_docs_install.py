"""Check the install instructions in the docs: the clone commands, the requirements and START_HERE.html."""
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]
REPO_URL = "https://github.com/MikkelAlnor/GrantLattice.git"
# The docs that show the clone command. Each one must have at least one.
CLONE_DOCS = ("README.md", "START_HERE.html", "docs/quickstart.svg")
# The other docs must not have an outdated clone command either.
OTHER_DOCS = ("SETUP.md", "FILES.md", "SECURITY.md", "WEEKLY_SCAN.md")
REQUIREMENT_DOCS = ("README.md", "SETUP.md", "START_HERE.html")
OPENCODE_V1_ERROR = 'V2 permissions are not supported by OpenCode V1. Use V1 "permission" rules or run opencode2.'
VOID_TAGS = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}


def read(name):
    return (ROOT / name).read_text(encoding="utf-8")


def version():
    return read("VERSION").strip()


def clone_commands(text):
    """Return each git clone command. Text such as "for a git clone" is not a command."""
    return [c.strip() for c in re.findall(r"git clone\s+(?=-|https?://)[^`<\n\"]*", text)]


def setup_section(heading):
    text = read("SETUP.md")
    start = text.index("## " + heading)
    end = text.find("\n## ", start + 1)
    return text[start:end if end != -1 else len(text)]


class CloneCommandTests(unittest.TestCase):
    def test_docs_show_a_clone_command(self):
        for name in CLONE_DOCS:
            self.assertTrue(clone_commands(read(name)), name)

    def test_clone_commands_use_the_release_tag_and_no_target_folder(self):
        expected = f"git clone --branch v{version()} {REPO_URL}"
        for name in CLONE_DOCS + OTHER_DOCS:
            for command in clone_commands(read(name)):
                # cmd and PowerShell 5.1 do not expand ~, so git makes a folder with the name "~".
                self.assertNotIn("~", command, f"{name}: {command}")
                # The tag must equal VERSION. FILES.md (release checklist) says to update it.
                self.assertEqual(command, expected, name)

    def test_clone_command_finder_skips_text(self):
        self.assertEqual(clone_commands("<b>Option B: git clone</b> (for a git clone)."), [])
        self.assertEqual(clone_commands(f"`git clone {REPO_URL} ~/GrantLattice`"),
                         [f"git clone {REPO_URL} ~/GrantLattice"])


class RequirementTests(unittest.TestCase):
    def test_requirements_name_opencode_2_and_python_3_9(self):
        for name in REQUIREMENT_DOCS:
            text = read(name)
            self.assertIn("OpenCode 2 or newer", text, name)
            self.assertIn("Python 3.9 or newer", text, name)
            self.assertNotIn("Python 3.8", text, name)

    def test_troubleshooting_has_the_opencode_v1_error(self):
        text = read("START_HERE.html")
        self.assertIn(OPENCODE_V1_ERROR, text)
        self.assertIn("Update OpenCode to version 2 or newer.", text)

    def test_setup_and_repair_check_the_project_folder(self):
        # Windows "Extract All" can give GrantLattice\GrantLattice. opencode.json applies only in the inner folder.
        for heading in ("Instructions for the OpenCode agent: configure the scan",
                        "Instructions for the OpenCode agent: repair the weekly scan"):
            section = setup_section(heading)
            self.assertIn("`GrantLattice/SETUP.md`", section, heading)
            self.assertIn("open the folder that contains `SETUP.md`", section, heading)

    def test_settings_copy_needs_no_shell_command(self):
        section = setup_section("Instructions for the OpenCode agent: configure the scan")
        self.assertIn("read `settings.md` and write its content to `settings.local.md`", section)

    def test_readme_has_the_quick_start_anchor(self):
        # START_HERE.html links to the setup video at README#quick-start on GitHub.
        self.assertIn("#quick-start", read("START_HERE.html"))
        self.assertRegex(read("README.md"), r"(?m)^## Quick start$")


class ReleaseZipTests(unittest.TestCase):
    def test_gitattributes_keeps_github_out_and_tests_in(self):
        lines = [line.split() for line in read(".gitattributes").splitlines()
                 if line.strip() and not line.startswith("#")]
        self.assertIn([".github/", "export-ignore"], lines)
        # Release checklist step 5 runs the tests from the ZIP.
        self.assertFalse([line for line in lines if line[0].strip("/").startswith("tests")])


class TagChecker(HTMLParser):
    """Collect tag balance errors, element ids, copy-button targets and links."""

    def __init__(self):
        super().__init__()
        self.stack, self.errors, self.ids, self.hrefs = [], [], [], []

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "a" and "href" in attrs:
            self.hrefs.append(attrs["href"])
        if tag not in VOID_TAGS:
            self.stack.append((tag, self.getpos()))

    def handle_startendtag(self, tag, attrs):
        if "id" in dict(attrs):
            self.ids.append(dict(attrs)["id"])

    def handle_endtag(self, tag):
        if tag in VOID_TAGS:
            return
        if not self.stack or self.stack[-1][0] != tag:
            self.errors.append(f"</{tag}> at line {self.getpos()[0]}, open: {self.stack[-1] if self.stack else None}")
            return
        self.stack.pop()


class StartHereHtmlTests(unittest.TestCase):
    def setUp(self):
        self.text = read("START_HERE.html")
        self.parser = TagChecker()
        self.parser.feed(self.text)
        self.parser.close()

    def test_tags_are_balanced(self):
        self.assertEqual(self.parser.errors, [])
        self.assertEqual(self.parser.stack, [])

    def test_copy_buttons_point_at_unique_ids(self):
        ids = self.parser.ids
        self.assertEqual(len(ids), len(set(ids)), "duplicate id")
        targets = re.findall(r"cp\('([^']+)',this\)", self.text)
        self.assertTrue(targets)
        self.assertEqual(len(targets), len(set(targets)), "two buttons copy the same text")
        for target in targets:
            self.assertIn(target, ids)

    def test_local_links_exist(self):
        for href in self.parser.hrefs:
            if href.startswith(("http://", "https://", "mailto:", "data:")):
                continue
            if href.startswith("#"):
                self.assertIn(href[1:], self.parser.ids, href)
            else:
                self.assertTrue((ROOT / href.split("#")[0]).exists(), href)


if __name__ == "__main__":
    unittest.main()
