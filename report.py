"""Compare data/ with the last snapshot and write a weekly report.

Usage: python3 report.py            -> write reports/YYYY-MM-DD.md and save the snapshot
       python3 report.py --baseline -> save only the snapshot (no report)

Each run saves the snapshot as state/history/YYYY-MM-DD.json (today's date) and as state/snapshot.json.
The report compares with the last scan before today (see baseline_file()), so a second run on
the same day gives the same report and keeps the NEW and CHANGED badges.

The script first validates data/ (validate.py). If the data has errors, it saves nothing and exits with code 1.
"""
import sys
if sys.version_info < (3, 9):
    print("GrantLattice needs Python 3.9 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import argparse
import json
import re
from datetime import date
from pathlib import Path

from build import configure_stdout, hide_reason, load, profile_filters, notice_days, project_meta, read_state, saved_marks, visible
from build import PYTHON_CMD, link_states
from build import due_date, due_within, parse_stay, settings, stay_fit, stay_last_date
from build import atomic_write, term_safe
import validate
from validate import _valid_https_url
from check_links import CERT_HELP

ROOT = Path(__file__).resolve().parent
SNAP = ROOT / "state" / "snapshot.json"
NOTICE_DAYS = notice_days()  # Read from the active settings file.
KEEP_HISTORY = 26  # Number of snapshots to keep in state/history/ (about six months of weekly scans).


def key(r):
    return f"{r.get('foundation','').strip().lower()}|{r.get('program','').strip().lower()}"


def plural(n, one, many=None):
    """Return the count and the word for it: plural(1, "listing") is "1 listing", plural(2, "listing") is "2 listings"."""
    return f"{n} {one if n == 1 else (many or one + 's')}"


MD_SPECIAL = re.compile(r"([\\`\[\]<>])")


def md(value):
    """Untrusted text for one Markdown line: whitespace runs (also line breaks) become one space,
    and \\ ` [ ] < > are escaped, so the text cannot add links, HTML or code to the report."""
    return MD_SPECIAL.sub(r"\\\1", " ".join(term_safe("" if value is None else value).split()))


def md_link(url):
    """A listing link for the report. A valid https URL stays clickable; the characters [ ] < > ` are percent-encoded."""
    if isinstance(url, str) and _valid_https_url(url):
        return url.replace("`", "%60").replace("<", "%3C").replace(">", "%3E").replace("[", "%5B").replace("]", "%5D")
    return md(url)


def line(r):
    d = md(r["deadline"] or "no deadline")
    amount = md(r.get("amount_text") or "amount unknown")
    dest = f" · 🌍 {md(r['region'])}" if r.get("region") and r["region"] != "Unspecified" else ""
    return (f"- **{d}** · {md(r['foundation'])} – {md(r['program'])} [{md(r['category'])}]{dest} · {amount}"
            f" · {md_link(r.get('link', ''))}")


def schedule(r):
    """Return the recurrence of a recurring listing as a string, or None. The schedule is stable; the next date is not."""
    rec = r.get("recurrence")
    if r.get("deadline_type") == "recurring" and isinstance(rec, list) and rec and all(isinstance(x, str) for x in rec):
        return "recurring:" + ",".join(rec)
    return None


def sig(r):
    """Stable deadline value. A recurring date would change every cycle, so use the schedule."""
    return schedule(r) or r["deadline"]


def prev_sig(value):
    """Same as sig() for a snapshot entry (old formats have no recurrence)."""
    deadline, details = snapshot_row(value)
    rec = details.get("recurrence") if details else None
    if isinstance(rec, list) and rec and all(isinstance(x, str) for x in rec):
        return "recurring:" + ",".join(rec)
    return deadline


def snapshot_row(value):
    """Return a snapshot entry's deadline and display fields."""
    if isinstance(value, dict):
        return value.get("deadline"), value
    return value, None


def report_title():
    """Build the report title from the project name and the active profile."""
    p = project_meta()
    focus = p["focus"]
    return f"{p['title']} weekly report ({md(focus)})"


def shortlist_section(rows, prev, today):
    """Return report lines for the listings marked Interested or Applied in state/marks.json."""
    marks = {k: e for k, e in saved_marks().items() if e.get("mark") in ("interested", "applied")}
    if not marks:
        return []
    by_key = {key(r): r for r in rows}
    mine = sorted((r for k, r in by_key.items() if k in marks), key=lambda r: (r["deadline"] is None, r["deadline"] or ""))
    out = [f"## Your shortlist ({len(mine)})"]
    for r in mine:
        e = marks[key(r)]
        out.append(line(r) + f" · {e['mark'].capitalize()}" + (f" · Note: {md(e['note'])}" if e.get("note") else ""))
    for k, e in marks.items():
        label = f"you marked it {e['mark'].capitalize()}"
        if k in by_key:
            previous = snapshot_row(prev[k])[0] if k in prev else None
            now = by_key[k]["deadline"]
            if k in prev and previous != now and prev_sig(prev[k]) != sig(by_key[k]) and (now or (previous and date.fromisoformat(previous) >= today)):
                out.append(f"- ⚠ Deadline changed: {md(by_key[k]['foundation'])} – {md(by_key[k]['program'])}: "
                           f"{md(previous or 'none')} → {md(now or 'none')} ({label})")
        elif k in prev:
            d = snapshot_row(prev[k])[1]
            name = f"{md(d.get('foundation', ''))} – {md(d.get('program', ''))}" if d else md(k)
            out.append(f"- ⚠ Removed: {name} ({label})")
    return out + [""]


def certificate_problem():
    """True if the last link check found that Python cannot check HTTPS certificates.

    check_links.py then saves "certificate_problem": true in state/links.json. Older files do not have the key.
    A missing or damaged file gives False here; link_states() prints the warning for a damaged file.
    """
    try:
        data = json.loads((ROOT / "state" / "links.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(data, dict) and data.get("certificate_problem") is True


def broken_links_section(shown):
    """Return report lines for the shown listings that state/links.json marks as broken (empty if none).

    If the last link check could not check certificates, the section starts with a warning.
    """
    links = link_states()
    broken = [r for r in shown if isinstance(r.get("link"), str) and links.get(r["link"]) == "broken"]
    out = []
    if certificate_problem():
        out += ["## Link check", f"⚠ {CERT_HELP} Until then, the link check cannot check all links.", ""]
    if broken:
        out += [f"## Broken links ({len(broken)})",
                *[f"- {md(r['foundation'])} – {md(r['program'])} · {md_link(r['link'])}" for r in broken], ""]
    return out


def stay_section(shown, stay, today):
    """Return report lines for the shown listings that fit the planned stay (build.stay_fit()), sorted by date.

    Without a planned stay, return no lines.
    """
    if not stay:
        return []
    fits, late = [], 0
    for r in shown:
        fit = stay_fit(r, stay, today)
        if fit == "fits":
            fits.append((stay_last_date(r, stay), r))
        late += fit == "too_late"
    fits.sort(key=lambda x: (x[0], x[1].get("foundation", "")))
    where = f"{md(stay['place'])}, " if stay["place"] else ""
    out = [f"## Fits your planned stay ({len(fits)})",
           f"Planned stay: {where}{stay['start']} to {stay['end']}. You can apply for these listings before the stay starts."]
    for last, r in fits:
        out.append(line(r if r["deadline"] else {**r, "deadline": f"{last} (rolling, {r['lead_time_days']} days before the stay)"}))
    out.append(f"{late} {'listing is' if late == 1 else 'listings are'} too late for your stay: "
               f"the next deadline is after the stay starts.")
    return out + [""]


def breakdown(reasons):
    counts = {}
    for why in reasons:
        counts[why] = counts.get(why, 0) + 1
    return " · ".join(f"{md(k)}: {n}" for k, n in counts.items())


def hidden_breakdown(hidden):
    return breakdown(hide_reason(r, PF) for r in hidden)


def also(n, what, reasons):
    """One closing line for a section: how many hidden listings it leaves out (empty if none).

    `what` holds the singular and plural wording, e.g. "new listing/new listings".
    """
    one, many = what.split("/")
    return [f"Also {plural(n, one, many)} hidden by your profile ({breakdown(reasons)}).", ""] if n else []


def foundation_of(k):
    """Return the foundation part of a listing key ('foundation|program', lower case)."""
    return k.split("|", 1)[0]


def new_foundations(rows, prev):
    """Return {foundation key: [rows]} for foundations that have no listing in the previous snapshot."""
    known = {foundation_of(k) for k in prev}
    out = {}
    for r in rows:
        f = foundation_of(key(r))
        if f and f not in known:
            out.setdefault(f, []).append(r)
    return out


def foundation_line(rs):
    """One report line for a new foundation: name, programs and where the listing came from."""
    r = rs[0]
    found = " · found by the search for new foundations" if any(x.get("source_file") == "discovered" for x in rs) else ""
    progs = "; ".join(md(x.get("program", "")) for x in rs[:3]) + (f" (+{len(rs) - 3} more)" if len(rs) > 3 else "")
    return f"- **{md(r.get('foundation', ''))}**: {progs}{found}"


def new_report_path(folder, day):
    """Return reports/DAY.md, or DAY-2.md, DAY-3.md ... if the file exists, so a report is never overwritten."""
    path, n = folder / f"{day}.md", 1
    while path.exists():
        n += 1
        path = folder / f"{day}-{n}.md"
    return path


def history_dir():
    """Return the folder with one snapshot per scan day (state/history/)."""
    return SNAP.parent / "history"


def history_files():
    """Return the snapshots in state/history/, oldest first. Only files named YYYY-MM-DD.json count."""
    folder = history_dir()
    if not folder.is_dir():
        return []
    return sorted(f for f in folder.glob("*.json") if re.fullmatch(r"\d{4}-\d{2}-\d{2}", f.stem))


def baseline_file(today):
    """Return the snapshot that the report compares with, or None for a first scan.

    Rule:
    1. Use the newest state/history/<date>.json with a date before today.
    2. If there is no such file and state/history/ has no file for today, use state/snapshot.json.
       This is an install from before the history folder existed.
    3. If only today's history file exists (a second run on the day of the first scan), return None.
       The report is then a first scan again.
    When rule 2 applies, main() copies state/snapshot.json into state/history/ with a date before today
    (see keep_legacy_snapshot()), so a second run on the same day finds it with rule 1.
    """
    day = today.isoformat()
    older = [f for f in history_files() if f.stem < day]
    if older:
        return older[-1]
    if not (history_dir() / f"{day}.json").exists():
        return SNAP
    return None


def keep_legacy_snapshot(prev, today):
    """Copy the snapshot of an install from before state/history/ into the history folder.

    The file gets the date of state/snapshot.json, or yesterday if that date is not before today.
    """
    stamp = date.fromtimestamp(SNAP.stat().st_mtime)
    day = stamp if stamp < today else date.fromordinal(today.toordinal() - 1)
    folder = history_dir()
    folder.mkdir(parents=True, exist_ok=True)
    atomic_write(folder / f"{day.isoformat()}.json", json.dumps(prev, ensure_ascii=False, indent=1))


def save_snapshot(snap, today):
    """Write the snapshot to state/history/<today>.json and state/snapshot.json. Delete the oldest history files.

    Each file is written atomically (build.atomic_write()), so a failed write keeps the old file.
    """
    body = json.dumps(snap, ensure_ascii=False, indent=1)
    folder = history_dir()
    folder.mkdir(parents=True, exist_ok=True)
    atomic_write(folder / f"{today.isoformat()}.json", body)
    atomic_write(SNAP, body)
    for old in history_files()[:-KEEP_HISTORY]:
        old.unlink()


def parse_args(argv=()):
    """Read the command-line options. --help prints the help and exits; an unknown option exits with code 2."""
    parser = argparse.ArgumentParser(prog="report.py", description=__doc__, allow_abbrev=False,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--baseline", action="store_true", help="save only the snapshot (no report)")
    return parser.parse_args(list(argv))


def data_errors():
    """Print the errors that validate.py finds in data/ and return True if there are any.

    The report and the snapshot are made only from valid data, as in build.py.
    """
    errors, _ = validate.validate(ROOT)
    if not errors:
        return False
    # The errors can quote text from the data files, so terminal control characters are removed.
    print("The data has problems, so no report was written and no snapshot was saved:")
    for error in errors:
        print("  -", term_safe(error))
    print(f"Fix the data ({PYTHON_CMD} validate.py shows the problems), then run {PYTHON_CMD} report.py again.")
    return True


def main(argv=()):
    """Write the report. argv holds the command-line options; the script passes sys.argv[1:].

    Return the exit code: 0, or 1 if the data has errors.
    """
    configure_stdout()
    args = parse_args(argv)
    if data_errors():
        return 1
    global PF
    PF = profile_filters()
    rows, today = load(), date.today()
    snap_now = {key(r): {
        "deadline": r["deadline"], "foundation": r.get("foundation", ""),
        "program": r.get("program", ""), "category": r.get("category", ""),
        "link": r.get("link", ""),
        **({"recurrence": r["recurrence"]} if schedule(r) else {}),
    } for r in rows}
    shown, hidden = visible(rows, PF)
    active = set(PF["active_categories"])
    SNAP.parent.mkdir(exist_ok=True)
    if args.baseline:
        save_snapshot(snap_now, today)
        print(f"Snapshot saved ({plural(len(rows), 'listing')}).")
        return 0
    base = baseline_file(today)
    prev = read_state(base, {}, "this counts as a first scan") if base else {}
    if not isinstance(prev, dict):
        prev = {}
    if base == SNAP and prev:
        keep_legacy_snapshot(prev, today)
    # First scan: everything is new, so summarise instead of listing every listing as NEW.
    first = not prev

    new = [] if first else [r for r in shown if key(r) not in prev]
    new_found = {} if first else new_foundations(shown, prev)
    hidden_found = {} if first else {f: rs for f, rs in new_foundations(hidden, prev).items() if f not in new_found}
    current_keys = {key(r) for r in rows}
    # Removed listings whose grant type the profile hides are not reported.
    removed_keys = [k for k in prev if k not in current_keys
                    and (snapshot_row(prev[k])[1] or {}).get("category", "") in active | {""}]
    removed_deadline = []
    for r in shown:
        k = key(r)
        if k not in prev or r["deadline"] is not None:
            continue
        previous, _ = snapshot_row(prev[k])
        if previous and date.fromisoformat(previous) >= today:
            removed_deadline.append((r, previous))
    is_changed = lambda r: (key(r) in prev and r["deadline"] and snapshot_row(prev[key(r)])[0] != r["deadline"]
                            and prev_sig(prev[key(r)]) != sig(r))
    changed = [r for r in shown if is_changed(r)]
    # Hidden listings are not listed one by one, but each section says how many it leaves out.
    hidden_new = [] if first else [r for r in hidden if key(r) not in prev]
    hidden_removed = [snapshot_row(prev[k])[1]["category"] for k in prev if k not in current_keys
                      and (snapshot_row(prev[k])[1] or {}).get("category", "") not in active | {""}]
    hidden_lost = [r for r in hidden if key(r) in prev and r["deadline"] is None
                   and snapshot_row(prev[key(r)])[0] and date.fromisoformat(snapshot_row(prev[key(r)])[0]) >= today]
    hidden_changed = [r for r in hidden if is_changed(r)]
    why = lambda rows_: (hide_reason(r, PF) for r in rows_)
    # The dashboard counts the same dates (build.due_date()): a rolling listing gets its last day before the planned stay.
    stay = parse_stay(settings().get("Planned stay"))
    upcoming = due_within(shown, NOTICE_DAYS, stay, today)
    due_line = lambda r: line(r if r["deadline"] else {
        **r, "deadline": f"{due_date(r, stay, today)} (rolling, {r['lead_time_days']} days before the stay)"})

    def removed_line(k):
        _, details = snapshot_row(prev[k])
        if not details:
            return f"- {md(k)}"
        return (f"- **{md(details.get('foundation', ''))} – {md(details.get('program', ''))}** "
                f"[{md(details.get('category', ''))}] · {md_link(details.get('link', ''))}")

    out = [f"# {report_title()} · {today.isoformat()}", "",
           *([f"{plural(len(hidden), 'listing')} hidden by your profile ({hidden_breakdown(hidden)}).", ""] if hidden else []),
           f"{plural(len(shown), 'listing')} shown" + (f" · {len(hidden)} hidden by your profile" if hidden else "")
           + f" · {sum(1 for r in shown if r['deadline'])} with a known deadline", "",
           *shortlist_section(rows, prev, today),
           *stay_section(shown, parse_stay(settings().get("Planned stay")), today),
           f"## Deadlines within {NOTICE_DAYS} days ({len(upcoming)})", *map(due_line, upcoming), "",
           *([f"## First scan: {plural(len(rows), 'listing')} found", f"{len(shown)} shown" + (f", {len(hidden)} hidden by your profile" if hidden else "")
              + ". Open `dashboard.html` to see them all.", ""] if first else
             [f"## New foundations since the last scan ({len(new_found)})", *map(foundation_line, new_found.values()),
              *(["To stop a foundation, tell OpenCode: \"Exclude <foundation>\"."] if new_found else []), "",
              *also(len(hidden_found), "new foundation/new foundations", why(rs[0] for rs in hidden_found.values())),
              f"## New listings since the last scan ({len(new)})", *map(line, new), "",
              *also(len(hidden_new), "new listing/new listings", why(hidden_new))]),
           f"## Removed since the last scan ({len(removed_keys)})", *[removed_line(k) for k in removed_keys], "",
           *also(len(hidden_removed), "removed listing/removed listings", [f"grant type: {c}" for c in hidden_removed]),
           f"## Deadline removed ({len(removed_deadline)})",
           *[line(r) + f" (previously: {md(previous)})" for r, previous in removed_deadline], "",
           *also(len(hidden_lost), "listing with a removed deadline/listings with a removed deadline", why(hidden_lost)),
           f"## New or changed deadlines ({len(changed)})",
           *[line(r) + f" (previously: {md(snapshot_row(prev[key(r)])[0] or 'none')})" for r in changed], "",
           *also(len(hidden_changed), "listing with a changed deadline/listings with a changed deadline", why(hidden_changed))]
    out += broken_links_section(shown)
    report = new_report_path(ROOT / "reports", today.isoformat())
    report.parent.mkdir(exist_ok=True)
    atomic_write(report, "\n".join(out))
    atomic_write(ROOT / "state" / "last_scan.json", json.dumps({
        "date": today.isoformat(), "new": [key(r) for r in new],
        "new_foundations": sorted(rs[0].get("foundation", "") for rs in new_found.values()),
        "changed": {key(r): snapshot_row(prev[key(r)])[0] for r in changed},
        "removed": removed_keys}, ensure_ascii=False, indent=1))
    save_snapshot(snap_now, today)
    print(term_safe("\n".join(out)))  # The report has text from web pages: no terminal control sequences.
    print(f"\nReport saved: {report}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
