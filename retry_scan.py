"""Start the weekly scan again when it failed because the computer had no internet.

Usage: python3 retry_scan.py            -> check the last weekly scan and start it again if needed
       python3 retry_scan.py --dry-run  -> show what the check would do; start nothing, save nothing
       python3 retry_scan.py --help     -> show this usage and stop

The automation "Retry weekly scan – GrantLattice" runs this script every 30 minutes
(SETUP.md, setup step 6). When the computer sleeps at the scan time, OpenCode can
start the scan during a short wake without internet. The scan then stops at once
with "API Error: Can't reach the API server" (ENOTFOUND). This script starts the
automation "Weekly scan – GrantLattice" once more ("run now") only if all of these
are true:

1. The weekly scan automation of this folder is active.
2. The last turn in its session failed with a network error, in the last 7 days.
3. That turn started with the weekly scan prompt, not with a message from a person.
4. This failure was not retried before, and there were fewer than 2 retries this week.
5. The session is not busy.
6. The internet works: one HEAD request to models.opencode.ai, the server that
   OpenCode itself uses for its model list. The request sends no data.

The script talks to OpenCode through the `opencode api` command. It changes no
automation, no session and no file except state/retry.json. If the opencode command
is not on the PATH, set the environment variable GRANTLATTICE_OPENCODE to its path.
"""
import sys
if sys.version_info < (3, 9):
    print("GrantLattice needs Python 3.9 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import argparse
import json
import os
import re
import shutil
import ssl
import subprocess
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from pathlib import Path

from build import atomic_write, configure_stdout, term_safe

ROOT = Path(__file__).resolve().parent
STATE_FILE = ROOT / "state" / "retry.json"
# The names and the prompt that SETUP.md uses. tests/test_retry_scan.py checks that they agree.
WEEKLY_NAME = "Weekly scan – GrantLattice"
RETRY_NAME = "Retry weekly scan – GrantLattice"
SCAN_PROMPT = "Run the weekly scan as described in WEEKLY_SCAN.md"
MAX_PER_WEEK = 2
MAX_AGE = timedelta(days=7)
ONLINE_URL = "https://models.opencode.ai/"
# Error messages of a model request that could not reach the internet (a sleeping or offline computer).
NETWORK_ERROR = re.compile(
    r"ENOTFOUND|EAI_AGAIN|ENETUNREACH|EHOSTUNREACH|ECONNREFUSED|ECONNRESET|ETIMEDOUT|getaddrinfo|"
    r"Can't reach the API server|Cannot connect to API|Unable to connect|fetch failed|"
    r"ConnectionRefused|FailedToOpenSocket",
    re.IGNORECASE,
)
# IDs go into the API paths. OpenCode IDs have only letters, digits and "_", so anything else is refused.
SAFE_ID = re.compile(r"[A-Za-z0-9_-]{1,100}")


class OpenCodeError(Exception):
    """OpenCode did not answer, or it answered with an error."""


def find_opencode():
    """Return the opencode command, or None: GRANTLATTICE_OPENCODE, else the PATH, else a common install folder."""
    override = os.environ.get("GRANTLATTICE_OPENCODE", "").strip()
    if override:
        return override
    found = shutil.which("opencode")
    if found:
        return found
    home = Path.home()
    if os.name == "nt":
        appdata = os.environ.get("APPDATA", "")
        candidates = ([Path(appdata) / "npm" / "opencode.cmd"] if appdata else []) + \
                     [home / "scoop" / "shims" / "opencode.exe"]
    else:
        candidates = [home / ".opencode" / "bin" / "opencode", Path("/opt/homebrew/bin/opencode"),
                      Path("/usr/local/bin/opencode")]
    for path in candidates:
        if path.is_file():
            return str(path)
    return None


def make_api(command):
    """Return api(method, path): one request to the running OpenCode server through `opencode api`.

    The arguments have no spaces, quotes or "&", so they pass unchanged through an npm opencode.cmd on Windows.
    """
    def api(method, path):
        try:
            proc = subprocess.run([command, "api", method, path], stdin=subprocess.DEVNULL,
                                  stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        except (OSError, subprocess.SubprocessError) as exc:
            raise OpenCodeError(f"opencode api {method} {path}: {exc}") from None
        out = proc.stdout.decode("utf-8", "replace").strip()
        try:
            body = json.loads(out) if out else {}
        except ValueError:
            body = None
        if proc.returncode != 0 or not isinstance(body, dict) or "_tag" in body:
            detail = body.get("message") if isinstance(body, dict) else None
            detail = detail or proc.stderr.decode("utf-8", "replace").strip() or out or f"exit code {proc.returncode}"
            raise OpenCodeError(f"opencode api {method} {path}: {detail[:300]}")
        return body
    return api


def is_online(url=ONLINE_URL, timeout=10):
    """True if the internet works. Any HTTP answer counts, and so does a certificate problem:
    the server answered, even if Python cannot check its certificate. Proxy settings are used."""
    try:
        urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=timeout).close()
    except urllib.error.HTTPError:
        return True
    except urllib.error.URLError as exc:
        return isinstance(exc.reason, ssl.SSLError)
    except (OSError, ValueError):
        return False
    return True


def week_start(now):
    """Return the Monday of the week of now as YYYY-MM-DD."""
    return (now.date() - timedelta(days=now.weekday())).isoformat()


def load_state(path=None):
    """Return the saved state. A missing or damaged file gives a new state."""
    path = STATE_FILE if path is None else path
    state = {"handled": [], "week": "", "retries": 0}
    try:
        saved = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return state
    if isinstance(saved, dict):
        if isinstance(saved.get("handled"), list):
            state["handled"] = [h for h in saved["handled"] if isinstance(h, str)][-10:]
        if isinstance(saved.get("week"), str):
            state["week"] = saved["week"]
        if isinstance(saved.get("retries"), int) and not isinstance(saved.get("retries"), bool):
            state["retries"] = saved["retries"]
    return state


def save_state(state, path=None):
    path = Path(STATE_FILE if path is None else path)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_write(path, json.dumps(state, indent=1) + "\n")


def same_folder(a, b):
    """True if two paths name the same folder. Links, a trailing slash and (on Windows) letter case do not matter."""
    if not a or not b:
        return False
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError, TypeError):
        return False


def find_weekly(automations, root=None):
    """Return (automation, None) for the one active weekly scan of this folder, or (None, reason)."""
    root = ROOT if root is None else root
    named = [a for a in automations if isinstance(a, dict) and a.get("name") == WEEKLY_NAME]
    if not named:
        return None, f'there is no automation "{WEEKLY_NAME}".'
    here = [a for a in named if same_folder(a.get("directory"), root)]
    if not here:
        return None, f'the automation "{WEEKLY_NAME}" belongs to another folder.'
    active = [a for a in here if a.get("status") == "active"]
    if not active:
        return None, "the weekly scan is paused."
    if len(active) > 1:
        return None, f'{len(active)} weekly scans are active in this folder. Write "Repair the weekly scan."'
    return active[0], None


def scan_session(automation):
    """Return the session that receives the prompt of the weekly scan, or None."""
    action = automation.get("action") or {}
    if not isinstance(action, dict) or action.get("type") != "prompt":
        return None
    target = action.get("to") or {}
    if not isinstance(target, dict) or target.get("subagent"):
        return None
    return target.get("session") or automation.get("sessionID")


def failed_scan(messages, automation_id, now):
    """Return (failure, None) if the newest turn is a weekly scan that failed with a network error
    in the last 7 days, else (None, reason). messages: the session's messages, newest first."""
    idle = next((m for m in messages if isinstance(m, dict) and m.get("type") == "idle"), None)
    if idle is None:
        return None, "the session has no finished turn yet."
    outcome = idle.get("outcome")
    if outcome != "failed":
        return None, f"the last turn ended with '{outcome}'."
    error = str((idle.get("error") or {}).get("message") or "")
    if not NETWORK_ERROR.search(error):
        return None, "the last turn failed, but not because of the network: " + (error or "unknown error")
    created = (idle.get("time") or {}).get("created")
    if not isinstance(created, (int, float)) or now - datetime.fromtimestamp(created / 1000) > MAX_AGE:
        return None, "the last failure is older than 7 days."
    if not idle.get("id"):
        return None, "the last turn has no ID."
    older = messages[messages.index(idle) + 1:]
    start = next((m for m in older if isinstance(m, dict) and m.get("type") in ("user", "synthetic")), None)
    from_scan = start is not None and (
        str(start.get("id", "")).startswith(f"msg_{automation_id}_")
        or str(start.get("text", "")).lstrip().startswith(SCAN_PROMPT))
    if not from_scan:
        return None, "the failed turn was not the start of a weekly scan."
    return {"id": str(idle["id"]), "error": error}, None


def check(api, online, now, state, dry_run=False, root=None):
    """Check the weekly scan once and start it again if all conditions are true.

    api(method, path) asks OpenCode, online() checks the internet. state changes in place.
    Return the message for the output of the automation.
    """
    automations = api("GET", "/api/experimental/automation").get("data") or []
    automation, reason = find_weekly(automations, root)
    if automation is None:
        return "No retry: " + reason
    automation_id = str(automation.get("id") or "")
    session = str(scan_session(automation) or "")
    if not SAFE_ID.fullmatch(automation_id) or not SAFE_ID.fullmatch(session):
        return "No retry: the weekly scan does not send its prompt to a session that this script can check."
    messages = api("GET", f"/api/session/{session}/message?order=desc").get("data") or []
    failure, reason = failed_scan(messages, automation_id, now)
    if failure is None:
        return "No retry: " + reason
    if failure["id"] in state["handled"]:
        return "No retry: this failure was already retried."
    week = week_start(now)
    if state["week"] != week:
        state["week"], state["retries"] = week, 0
    if state["retries"] >= MAX_PER_WEEK:
        return f"No retry: the scan was already started again {state['retries']} times this week."
    if session in (api("GET", "/api/session/active").get("data") or {}):
        return "No retry: the scan session is busy."
    if not online():
        return "No retry: no internet yet. The next check tries again."
    if dry_run:
        return "The check would start the weekly scan again now. The last scan failed with: " + failure["error"]
    api("POST", f"/api/experimental/automation/{automation_id}/run")
    state["handled"] = (state["handled"] + [failure["id"]])[-10:]
    state["retries"] += 1
    return (f"Started the weekly scan again (retry {state['retries']} of {MAX_PER_WEEK} this week). "
            "The last scan failed with: " + failure["error"])


def parse_args(argv):
    """Read the command-line options. --help prints the help and exits; an unknown option exits with code 2."""
    parser = argparse.ArgumentParser(prog="retry_scan.py", description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true",
                        help="show what the check would do; start nothing and save nothing")
    return parser.parse_args(list(argv))


def main(argv=()):
    """Check the weekly scan once. Return 0, or 1 if OpenCode cannot be asked."""
    args = parse_args(argv)
    configure_stdout()
    prefix = "Dry run: " if args.dry_run else ""
    command = find_opencode()
    if command is None:
        print(prefix + "Retry check failed: the opencode command was not found. Install the OpenCode "
              "command line, or set the environment variable GRANTLATTICE_OPENCODE to the path of opencode.")
        return 1
    state = load_state()
    before = json.dumps(state, sort_keys=True)
    try:
        message = check(make_api(command), is_online, datetime.now(), state, dry_run=args.dry_run)
    except OpenCodeError as exc:
        print(term_safe(f"{prefix}Retry check failed: {exc}", keep_newlines=False))
        return 1
    if not args.dry_run and json.dumps(state, sort_keys=True) != before:
        save_state(state)
    print(term_safe(prefix + message, keep_newlines=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
