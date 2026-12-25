"""Compare data/ with the last snapshot and write a weekly report.

Usage: python3 report.py            -> write reports/YYYY-MM-DD.md and update state/snapshot.json
       python3 report.py --baseline -> save only the snapshot (no report)
"""
import sys
if sys.version_info < (3, 8):
    print("GrantLattice needs Python 3.8 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import json
from datetime import date
from pathlib import Path

from build import configure_stdout, hide_reason, load, profile_filters, notice_days, project_meta, read_state, saved_marks, visible

ROOT = Path(__file__).parent
SNAP = ROOT / "state" / "snapshot.json"
NOTICE_DAYS = notice_days()  # Read from the active settings file.


def key(r):
    return f"{r.get('foundation','').strip().lower()}|{r.get('program','').strip().lower()}"


def line(r):
    d = r["deadline"] or "no deadline"
    amount = r.get("amount_text") or "amount unknown"
    dest = f" · 🌍 {r['region']}" if r.get("region") and r["region"] != "Unspecified" else ""
    return f"- **{d}** · {r['foundation']} – {r['program']} [{r['category']}]{dest} · {amount} · {r.get('link','')}"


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
    return f"{p['title']} weekly report ({focus})"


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
        out.append(line(r) + f" · {e['mark'].capitalize()}" + (f" · Note: {' '.join(e['note'].split())}" if e.get("note") else ""))
    for k, e in marks.items():
        label = f"you marked it {e['mark'].capitalize()}"
        if k in by_key:
            previous = snapshot_row(prev[k])[0] if k in prev else None
            now = by_key[k]["deadline"]
            if k in prev and previous != now and prev_sig(prev[k]) != sig(by_key[k]) and (now or (previous and date.fromisoformat(previous) >= today)):
                out.append(f"- ⚠ Deadline changed: {by_key[k]['foundation']} – {by_key[k]['program']}: "
                           f"{previous or 'none'} → {now or 'none'} ({label})")
        elif k in prev:
            d = snapshot_row(prev[k])[1]
            name = f"{d['foundation']} – {d['program']}" if d else k
            out.append(f"- ⚠ Removed: {name} ({label})")
    return out + [""]


def breakdown(reasons):
    counts = {}
    for why in reasons:
        counts[why] = counts.get(why, 0) + 1
    return " · ".join(f"{k}: {n}" for k, n in counts.items())


def hidden_breakdown(hidden):
    return breakdown(hide_reason(r, PF) for r in hidden)


def also(n, what, reasons):
    """One closing line for a section: how many hidden listings it leaves out (empty if none).

    `what` holds the singular and plural wording, e.g. "new listing/new listings".
    """
    one, many = what.split("/")
    return [f"Also {n} {one if n == 1 else many} hidden by your profile ({breakdown(reasons)}).", ""] if n else []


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
    progs = "; ".join(x.get("program", "") for x in rs[:3]) + (f" (+{len(rs) - 3} more)" if len(rs) > 3 else "")
    return f"- **{r.get('foundation', '')}**: {progs}{found}"


def new_report_path(folder, day):
    """Return reports/DAY.md, or DAY-2.md, DAY-3.md ... if the file exists, so a report is never overwritten."""
    path, n = folder / f"{day}.md", 1
    while path.exists():
        n += 1
        path = folder / f"{day}-{n}.md"
    return path


def main():
    configure_stdout()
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
    if "--baseline" in sys.argv:
        SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Snapshot saved ({len(rows)} listings).")
        return
    prev = read_state(SNAP, {}, "this counts as a first scan")
    if not isinstance(prev, dict):
        prev = {}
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
    upcoming = [r for r in shown if r["deadline"] and (date.fromisoformat(r["deadline"]) - today).days <= NOTICE_DAYS]

    def removed_line(k):
        _, details = snapshot_row(prev[k])
        if not details:
            return f"- {k}"
        return f"- **{details.get('foundation', '')} – {details.get('program', '')}** [{details.get('category', '')}] · {details.get('link', '')}"

    out = [f"# {report_title()} · {today.isoformat()}", "",
           *([f"{len(hidden)} listings hidden by your profile ({hidden_breakdown(hidden)}).", ""] if hidden else []),
           f"{len(shown)} listings shown" + (f" · {len(hidden)} hidden by your profile" if hidden else "")
           + f" · {sum(1 for r in shown if r['deadline'])} with a known deadline", "",
           *shortlist_section(rows, prev, today),
           f"## Deadlines within {NOTICE_DAYS} days ({len(upcoming)})", *map(line, upcoming), "",
           *([f"## First scan: {len(rows)} listings found", f"{len(shown)} shown" + (f", {len(hidden)} hidden by your profile" if hidden else "")
              + ". Open `dashboard.html` to see them all.", ""] if first else
             [f"## New foundations since the last scan ({len(new_found)})", *map(foundation_line, new_found.values()),
              *(["To stop a foundation, tell OpenCode: \"Exclude <foundation>\"."] if new_found else []), "",
              *also(len(hidden_found), "new foundation/new foundations", why(rs[0] for rs in hidden_found.values())),
              f"## New listings since the last scan ({len(new)})", *map(line, new), "",
              *also(len(hidden_new), "new listing/new listings", why(hidden_new))]),
           f"## Removed since the last scan ({len(removed_keys)})", *[removed_line(k) for k in removed_keys], "",
           *also(len(hidden_removed), "removed listing/removed listings", [f"grant type: {c}" for c in hidden_removed]),
           f"## Deadline removed ({len(removed_deadline)})",
           *[line(r) + f" (previously: {previous})" for r, previous in removed_deadline], "",
           *also(len(hidden_lost), "listing with a removed deadline/listings with a removed deadline", why(hidden_lost)),
           f"## New or changed deadlines ({len(changed)})",
           *[line(r) + f" (previously: {snapshot_row(prev[key(r)])[0] or 'none'})" for r in changed], "",
           *also(len(hidden_changed), "listing with a changed deadline/listings with a changed deadline", why(hidden_changed))]
    report = new_report_path(ROOT / "reports", today.isoformat())
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(out), encoding="utf-8")
    (ROOT / "state" / "last_scan.json").write_text(json.dumps({
        "date": today.isoformat(), "new": [key(r) for r in new],
        "new_foundations": sorted(rs[0].get("foundation", "") for rs in new_found.values()),
        "changed": {key(r): snapshot_row(prev[key(r)])[0] for r in changed},
        "removed": removed_keys}, ensure_ascii=False, indent=1), encoding="utf-8")
    SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(out))
    print(f"\nReport saved: {report}")


if __name__ == "__main__":
    main()
