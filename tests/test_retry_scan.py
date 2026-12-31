"""Tests for retry_scan.py: start the weekly scan again after it failed without internet."""
import contextlib
from datetime import datetime, timedelta
import io
import json
import os
from pathlib import Path
import re
import socket
import ssl
import subprocess
import sys
import tempfile
import unittest
import urllib.error
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import retry_scan

NOW = datetime(2027, 1, 4, 11, 0)  # a Monday
AUT = "aut_weekly1"
SES = "ses_scan1"
PROMPT = "Run the weekly scan as described in WEEKLY_SCAN.md in the project folder. Reply with the report."
ERROR = "API Error: Can't reach the API server — check your internet or DNS (ENOTFOUND)"


def ms(moment):
    return int(moment.timestamp() * 1000)


def weekly(**changes):
    automation = {"id": AUT, "name": retry_scan.WEEKLY_NAME, "status": "active", "directory": str(ROOT),
                  "sessionID": "ses_creator",
                  "action": {"type": "prompt", "prompt": PROMPT, "to": {"session": SES}}}
    automation.update(changes)
    return automation


def turn(start_id=f"msg_{AUT}_3", start_type="synthetic", text=PROMPT, outcome="failed", error=ERROR,
         when=NOW - timedelta(hours=1), idle_id="msg_idle1"):
    """The messages of one turn, newest first: the end of the turn, the reply and the message that started it."""
    started = when - timedelta(minutes=90)
    return [
        {"id": idle_id, "type": "idle", "outcome": outcome, "time": {"created": ms(when)},
         **({"error": {"type": "provider.unknown", "message": error}} if error else {})},
        {"id": "msg_reply", "type": "assistant", "time": {"created": ms(started)}},
        {"id": start_id, "type": start_type, "text": text, "time": {"created": ms(started)}},
        {"id": "msg_date", "type": "system", "text": "Today's date is now: Mon Jan 04 2027",
         "time": {"created": ms(started)}},
    ]


class FakeOpenCode:
    """Answers like `opencode api` and records the requests."""

    def __init__(self, automations=None, messages=None, active=None):
        self.automations = [weekly()] if automations is None else automations
        self.messages = turn() if messages is None else messages
        self.active = {} if active is None else active
        self.calls = []

    def __call__(self, method, path):
        self.calls.append((method, path))
        if (method, path) == ("GET", "/api/experimental/automation"):
            return {"data": self.automations}
        if (method, path) == ("GET", f"/api/session/{SES}/message?order=desc"):
            return {"data": self.messages}
        if (method, path) == ("GET", "/api/session/active"):
            return {"data": self.active}
        if (method, path) == ("POST", f"/api/experimental/automation/{AUT}/run"):
            return {"data": {"id": AUT, "running": True}}
        raise AssertionError(f"unexpected request: {method} {path}")

    @property
    def started(self):
        return [call for call in self.calls if call[0] == "POST"]


def new_state():
    return {"handled": [], "week": "", "retries": 0}


class CheckTests(unittest.TestCase):
    def check(self, api, online=True, state=None, dry_run=False, now=NOW):
        state = new_state() if state is None else state
        return retry_scan.check(api, lambda: online, now, state, dry_run=dry_run, root=ROOT), state

    def test_network_failure_of_the_scan_starts_it_again_once(self):
        api = FakeOpenCode()
        message, state = self.check(api)
        self.assertTrue(message.startswith("Started the weekly scan again (retry 1 of 2 this week)."), message)
        self.assertIn("ENOTFOUND", message)
        self.assertEqual(api.started, [("POST", f"/api/experimental/automation/{AUT}/run")])
        self.assertEqual(state, {"handled": ["msg_idle1"], "week": "2027-01-04", "retries": 1})
        # The next check sees the same failure and starts nothing.
        again = FakeOpenCode()
        message, state = self.check(again, state=state)
        self.assertEqual(message, "No retry: this failure was already retried.")
        self.assertEqual(again.started, [])

    def test_the_weekly_scan_prompt_typed_by_a_person_counts(self):
        api = FakeOpenCode(messages=turn(start_id="msg_user1", start_type="user",
                                         text="Run the weekly scan as described in WEEKLY_SCAN.md."))
        message, _ = self.check(api)
        self.assertTrue(message.startswith("Started"), message)

    def test_cases_without_a_retry(self):
        cases = {
            "no automation": (FakeOpenCode(automations=[]), "there is no automation"),
            "other folder": (FakeOpenCode(automations=[weekly(directory=str(ROOT / "other"))]),
                             "belongs to another folder"),
            "no folder": (FakeOpenCode(automations=[weekly(directory="")]), "belongs to another folder"),
            "paused": (FakeOpenCode(automations=[weekly(status="paused")]), "the weekly scan is paused"),
            "two active": (FakeOpenCode(automations=[weekly(), weekly(id="aut_weekly2")]),
                           "Repair the weekly scan"),
            "prompt to a subagent": (FakeOpenCode(automations=[weekly(action={
                "type": "prompt", "prompt": PROMPT, "to": {"subagent": "general"}})]), "does not send its prompt"),
            "shell action": (FakeOpenCode(automations=[weekly(action={"type": "shell", "command": "x"})]),
                             "does not send its prompt"),
            "unsafe session ID": (FakeOpenCode(automations=[weekly(action={
                "type": "prompt", "prompt": PROMPT, "to": {"session": "ses_1&x=1"}})]), "does not send its prompt"),
            "no turn yet": (FakeOpenCode(messages=[]), "no finished turn"),
            "succeeded": (FakeOpenCode(messages=turn(outcome="succeeded", error=None)), "ended with 'succeeded'"),
            "interrupted": (FakeOpenCode(messages=turn(outcome="interrupted", error=None)),
                            "ended with 'interrupted'"),
            "other error": (FakeOpenCode(messages=turn(error="API Error: 429 rate limit exceeded")),
                            "not because of the network"),
            "message from a person": (FakeOpenCode(messages=turn(start_id="msg_u", start_type="user",
                                                                 text="Summarize the report")),
                                      "not the start of a weekly scan"),
            "agent result": (FakeOpenCode(messages=turn(start_id="msg_r",
                                                        text='<background-result kind="subagent">')),
                             "not the start of a weekly scan"),
            "older than 7 days": (FakeOpenCode(messages=turn(when=NOW - timedelta(days=8))), "older than 7 days"),
            "busy": (FakeOpenCode(active={SES: {"type": "running"}}), "the scan session is busy"),
        }
        for name, (api, words) in cases.items():
            with self.subTest(name):
                message, state = self.check(api)
                self.assertTrue(message.startswith("No retry: "), message)
                self.assertIn(words, message)
                self.assertEqual(api.started, [])
                self.assertEqual(state["handled"], [])

    def test_only_the_newest_turn_counts(self):
        newer = turn(outcome="succeeded", error=None, idle_id="msg_idle2", start_id="msg_u", start_type="user",
                     text="Thanks")
        api = FakeOpenCode(messages=newer + turn())
        message, _ = self.check(api)
        self.assertEqual(message, "No retry: the last turn ended with 'succeeded'.")

    def test_no_internet_waits_for_the_next_check(self):
        message, state = self.check(FakeOpenCode(), online=False)
        self.assertEqual(message, "No retry: no internet yet. The next check tries again.")
        self.assertEqual(state["handled"], [])
        api = FakeOpenCode()
        message, state = self.check(api, state=state)
        self.assertTrue(message.startswith("Started"), message)
        self.assertEqual(len(api.started), 1)

    def test_at_most_two_retries_a_week(self):
        state = {"handled": ["msg_a", "msg_b"], "week": "2027-01-04", "retries": 2}
        api = FakeOpenCode()
        message, state = self.check(api, state=state, now=NOW + timedelta(days=4))  # Friday, same week
        self.assertEqual(message, "No retry: the scan was already started again 2 times this week.")
        self.assertEqual(api.started, [])
        # A new week starts with no retries.
        later = NOW + timedelta(days=7)
        api = FakeOpenCode(messages=turn(when=later - timedelta(hours=1), idle_id="msg_idle9"))
        message, state = self.check(api, state=state, now=later)
        self.assertTrue(message.startswith("Started the weekly scan again (retry 1 of 2"), message)
        self.assertEqual((state["week"], state["retries"]), ("2027-01-11", 1))
        self.assertEqual(state["handled"], ["msg_a", "msg_b", "msg_idle9"])

    def test_dry_run_starts_nothing(self):
        api = FakeOpenCode()
        message, state = self.check(api, dry_run=True)
        self.assertTrue(message.startswith("The check would start the weekly scan again now."), message)
        self.assertEqual(api.started, [])
        self.assertEqual(state["handled"], [])

    def test_the_folder_comparison_ignores_a_trailing_separator(self):
        api = FakeOpenCode(automations=[weekly(directory=str(ROOT) + os.sep)])
        message, _ = self.check(api)
        self.assertTrue(message.startswith("Started"), message)

    def test_network_errors(self):
        for text in (ERROR, "Cannot connect to API: getaddrinfo ENOTFOUND api.openai.com",
                     "Unable to connect. Is the computer able to access the url?", "TypeError: fetch failed",
                     "connect ETIMEDOUT 1.2.3.4:443", "getaddrinfo EAI_AGAIN api.anthropic.com"):
            self.assertRegex(text, retry_scan.NETWORK_ERROR)
        for text in ("API Error: 529 Overloaded", "API Error: 401 invalid x-api-key",
                     "rate limit exceeded", "The model returned no answer"):
            self.assertNotRegex(text, retry_scan.NETWORK_ERROR)

    def test_week_start_is_monday(self):
        self.assertEqual(retry_scan.week_start(NOW), "2027-01-04")
        self.assertEqual(retry_scan.week_start(datetime(2027, 1, 10, 23, 59)), "2027-01-04")  # Sunday
        self.assertEqual(retry_scan.week_start(datetime(2027, 1, 11, 0, 0)), "2027-01-11")


class StateTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name) / "state" / "retry.json"

    def test_missing_or_damaged_file_gives_a_new_state(self):
        self.assertEqual(retry_scan.load_state(self.path), new_state())
        self.path.parent.mkdir()
        self.path.write_bytes(b"[oops")
        self.assertEqual(retry_scan.load_state(self.path), new_state())
        self.path.write_text(json.dumps({"handled": "x", "week": 3, "retries": True}), encoding="utf-8")
        self.assertEqual(retry_scan.load_state(self.path), new_state())

    def test_save_and_load(self):
        state = {"handled": [f"msg_{i}" for i in range(12)], "week": "2027-01-04", "retries": 1}
        retry_scan.save_state(state, self.path)
        loaded = retry_scan.load_state(self.path)
        self.assertEqual(loaded["handled"], [f"msg_{i}" for i in range(2, 12)])  # the newest 10
        self.assertEqual((loaded["week"], loaded["retries"]), ("2027-01-04", 1))


class OpenCodeAccessTests(unittest.TestCase):
    def test_find_opencode(self):
        with patch.dict(os.environ, {"GRANTLATTICE_OPENCODE": "/x/opencode"}):
            self.assertEqual(retry_scan.find_opencode(), "/x/opencode")
        with patch.dict(os.environ, {"GRANTLATTICE_OPENCODE": ""}), \
                patch.object(retry_scan.shutil, "which", return_value="/bin/opencode"):
            self.assertEqual(retry_scan.find_opencode(), "/bin/opencode")
        with patch.dict(os.environ, {"GRANTLATTICE_OPENCODE": ""}), \
                patch.object(retry_scan.shutil, "which", return_value=None), \
                patch.object(Path, "is_file", return_value=False):
            self.assertIsNone(retry_scan.find_opencode())

    def run_api(self, returncode, stdout, stderr=b""):
        done = subprocess.CompletedProcess([], returncode, stdout, stderr)
        with patch.object(retry_scan.subprocess, "run", return_value=done) as run:
            result = retry_scan.make_api("opencode")("GET", "/api/session/active")
        self.assertEqual(run.call_args.args[0], ["opencode", "api", "GET", "/api/session/active"])
        self.assertNotIn("shell", run.call_args.kwargs)
        return result

    def test_api_returns_the_answer(self):
        self.assertEqual(self.run_api(0, '{"data": {"ses_1": {"type": "running"}}}'.encode()),
                         {"data": {"ses_1": {"type": "running"}}})

    def test_api_errors(self):
        cases = (
            (1, b'{"_tag": "AutomationNotFoundError", "message": "Automation not found: aut_x"}', b"HTTP 404",
             "Automation not found"),
            (1, b"", b"Error: no server is running", "no server is running"),
            (0, b"<html>", b"", "<html>"),
        )
        for returncode, stdout, stderr, words in cases:
            with self.subTest(words), self.assertRaises(retry_scan.OpenCodeError) as cm:
                self.run_api(returncode, stdout, stderr)
            self.assertIn(words, str(cm.exception))
        with patch.object(retry_scan.subprocess, "run", side_effect=FileNotFoundError("opencode")), \
                self.assertRaises(retry_scan.OpenCodeError):
            retry_scan.make_api("opencode")("GET", "/api/session/active")

    def test_online_check(self):
        def answer(error):
            with patch.object(retry_scan.urllib.request, "urlopen", side_effect=error):
                return retry_scan.is_online()
        self.assertFalse(answer(urllib.error.URLError(socket.gaierror(8, "nodename nor servname provided"))))
        self.assertFalse(answer(urllib.error.URLError(ConnectionRefusedError())))
        self.assertFalse(answer(socket.timeout("timed out")))
        self.assertTrue(answer(urllib.error.HTTPError(retry_scan.ONLINE_URL, 404, "Not Found", {}, None)))
        self.assertTrue(answer(urllib.error.URLError(ssl.SSLCertVerificationError("certificate verify failed"))))
        with patch.object(retry_scan.urllib.request, "urlopen") as urlopen:
            self.assertTrue(retry_scan.is_online())
        self.assertEqual(urlopen.call_args.args[0].get_method(), "HEAD")


class FixedClock(datetime):
    @classmethod
    def now(cls, tz=None):
        return NOW


class MainTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name) / "state" / "retry.json"
        stack = contextlib.ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.object(retry_scan, "STATE_FILE", self.state))
        stack.enter_context(patch.object(retry_scan, "ROOT", ROOT))
        stack.enter_context(patch.object(retry_scan, "find_opencode", return_value="opencode"))
        stack.enter_context(patch.object(retry_scan, "is_online", return_value=True))
        stack.enter_context(patch.object(retry_scan, "datetime", FixedClock))

    def run_main(self, argv=(), api=None):
        api = FakeOpenCode() if api is None else api
        with patch.object(retry_scan, "make_api", return_value=api), \
                contextlib.redirect_stdout(io.StringIO()) as out:
            code = retry_scan.main(list(argv))
        return code, out.getvalue(), api

    def test_retry_saves_the_state(self):
        code, out, api = self.run_main()
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Started the weekly scan again"), out)
        self.assertEqual(len(api.started), 1)
        self.assertEqual(json.loads(self.state.read_text(encoding="utf-8"))["handled"], ["msg_idle1"])
        with patch.object(retry_scan, "save_state") as save:
            code, out, api = self.run_main()
        self.assertEqual((code, out.strip()), (0, "No retry: this failure was already retried."))
        save.assert_not_called()  # nothing changed, so the file is not written again
        self.assertEqual(api.started, [])

    def test_dry_run_saves_nothing(self):
        code, out, api = self.run_main(["--dry-run"])
        self.assertEqual(code, 0)
        self.assertTrue(out.startswith("Dry run: The check would start the weekly scan again now."), out)
        self.assertEqual(api.started, [])
        self.assertFalse(self.state.exists())

    def test_problems_exit_with_code_1(self):
        def broken(method, path):
            raise retry_scan.OpenCodeError("opencode api GET /api/experimental/automation: Not Found")
        code, out, _ = self.run_main(api=broken)
        self.assertEqual(code, 1)
        self.assertIn("Retry check failed: opencode api GET /api/experimental/automation: Not Found", out)
        with patch.object(retry_scan, "find_opencode", return_value=None):
            code, out, _ = self.run_main(["--dry-run"])
        self.assertEqual(code, 1)
        self.assertIn("Dry run: Retry check failed: the opencode command was not found.", out)
        self.assertIn("GRANTLATTICE_OPENCODE", out)
        self.assertFalse(self.state.exists())

    def test_output_has_no_terminal_control_sequences(self):
        api = FakeOpenCode(messages=turn(error="ENOTFOUND \x1b[2J\x1b]0;title\x07 end\nnext"))
        code, out, _ = self.run_main(api=api)
        self.assertEqual(code, 0)
        self.assertNotIn("\x1b", out)
        self.assertEqual(out.count("\n"), 1)


class DocsAgreeTests(unittest.TestCase):
    """SETUP.md and WEEKLY_SCAN.md describe the same automations as retry_scan.py."""

    def setUp(self):
        self.setup = (ROOT / "SETUP.md").read_text(encoding="utf-8")
        self.scan = (ROOT / "WEEKLY_SCAN.md").read_text(encoding="utf-8")

    def test_setup_creates_both_automations(self):
        self.assertIn(f'name: "{retry_scan.WEEKLY_NAME}"', self.setup)
        self.assertIn(f'name: "{retry_scan.RETRY_NAME}"', self.setup)
        self.assertIn('action: { type: "shell", command: "python3 retry_scan.py" }', self.setup)
        self.assertIn('cron: "*/30 8-21 * * *"', self.setup)
        self.assertIn("python3 retry_scan.py --dry-run", self.setup)
        prompts = re.findall(r'prompt: "([^"]+)"', self.setup)
        self.assertTrue(prompts)
        for prompt in prompts:
            self.assertTrue(prompt.startswith(retry_scan.SCAN_PROMPT), prompt)

    def test_repair_and_schedule_change_handle_the_retry_automation(self):
        for heading in ("## Instructions for the OpenCode agent: repair the weekly scan",
                        "## Instructions for the OpenCode agent: change the search"):
            start = self.setup.index(heading)
            end = self.setup.find("\n## ", start + 1)
            self.assertIn(retry_scan.RETRY_NAME, self.setup[start:end], heading)

    def test_each_scan_checks_the_retry_automation(self):
        step1 = self.scan.split("1. **Check the project files.**", 1)[1].split("\n2. ", 1)[0]
        self.assertIn(retry_scan.RETRY_NAME, step1)
        self.assertIn("`retry_scan.py`", step1)

    def test_file_overview_lists_the_script_and_its_state(self):
        files = (ROOT / "FILES.md").read_text(encoding="utf-8")
        self.assertIn("| `retry_scan.py` |", files)
        self.assertIn("| `retry.json` |", files)


if __name__ == "__main__":
    unittest.main()
