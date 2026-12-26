"""Check that every listing's link still opens.

Usage: python3 check_links.py          -> print a summary, exit 1 if a link is broken
       python3 check_links.py --json   -> print the results as JSON

A link counts as broken when the server answers 404 or 410, or when the
host name does not resolve. Other answers (403, 429, timeouts) often come
from sites that block automated requests, so they are reported as
"check by hand" and do not fail the run.

Each run saves the results in state/links.json. The dashboard and the weekly
report use the file to show broken links.
"""
import sys
if sys.version_info < (3, 8):
    print("GrantLattice needs Python 3.8 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import concurrent.futures as cf
import json
import socket
from datetime import date
import urllib.error
import urllib.request
from pathlib import Path

from build import configure_stdout
from validate import _load_json

ROOT = Path(__file__).parent
HEADERS = {"User-Agent": "Mozilla/5.0 (GrantLattice link check)"}
BROKEN_CODES = {404, 410}
# Names in state/links.json for the states of check(). "manual" is "check by hand".
SAVED_STATES = {"ok": "ok", "broken": "broken", "manual": "check"}


def check(url, timeout=15):
    """Return (state, detail). state is 'ok', 'broken' or 'manual'."""
    for method in ("HEAD", "GET"):
        try:
            req = urllib.request.Request(url, headers=HEADERS, method=method)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                return "ok", str(resp.status)
        except urllib.error.HTTPError as e:
            if method == "HEAD" and e.code in (403, 405, 501):
                continue  # Some servers reject HEAD. Try GET.
            return ("broken" if e.code in BROKEN_CODES else "manual"), str(e.code)
        except urllib.error.URLError as e:
            if isinstance(e.reason, socket.gaierror):
                return "broken", "host not found"
            return "manual", str(e.reason)[:60]
        except (TimeoutError, socket.timeout):
            return "manual", "timeout"
        except Exception as e:  # noqa: BLE001 - report anything else for manual review
            return "manual", str(e)[:60]
    return "manual", "no answer"


def listings():
    for f in sorted((ROOT / "data").glob("*.json")):
        try:
            data = _load_json(f)
        except (OSError, ValueError):
            data = None
        if not isinstance(data, list):
            print(f"WARNING: data/{f.name} could not be read; its links were not checked. "
                  "Run python3 validate.py for details.", file=sys.stderr)
            continue
        for r in data:
            if isinstance(r, dict) and r.get("link"):
                yield f.name, r


def save(out, today=None):
    """Write the results to state/links.json: {"date", "links": {url: {"status", "code", "checked"}}}."""
    day = (today or date.today()).isoformat()
    links = {o["link"]: {"status": SAVED_STATES[o["state"]],
                         "code": int(o["detail"]) if o["detail"].isdigit() else None, "checked": day}
             for o in out}
    target = ROOT / "state" / "links.json"
    try:
        target.parent.mkdir(exist_ok=True)
        target.write_text(json.dumps({"date": day, "links": links}, ensure_ascii=False, indent=1), encoding="utf-8")
    except OSError as e:
        print(f"WARNING: state/links.json could not be saved ({e}). The dashboard shows no broken links.",
              file=sys.stderr)


def main(argv=None):
    configure_stdout()
    argv = sys.argv[1:] if argv is None else argv
    rows = list(listings())
    if not rows and not any((ROOT / "data").glob("*.json")):
        print("No listings yet. Nothing to check.")
        return 0
    with cf.ThreadPoolExecutor(16) as ex:
        results = list(ex.map(lambda fr: (fr, check(fr[1]["link"])), rows))
    out = [{"file": f, "foundation": r.get("foundation"), "program": r.get("program"),
            "link": r["link"], "state": state, "detail": detail}
           for (f, r), (state, detail) in results]
    broken = [o for o in out if o["state"] == "broken"]
    manual = [o for o in out if o["state"] == "manual"]
    save(out)
    if "--json" in argv:
        print(json.dumps(out, ensure_ascii=False, indent=1))
    else:
        print(f"Checked {len(out)} links: {len(out) - len(broken) - len(manual)} ok, "
              f"{len(broken)} broken, {len(manual)} to check by hand.")
        for title, group in (("Broken", broken), ("Check by hand", manual)):
            if group:
                print(f"\n{title}:")
                for o in group:
                    print(f"- [{o['detail']}] {o['file']}: {o['foundation']} – {o['program']}\n  {o['link']}")
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
