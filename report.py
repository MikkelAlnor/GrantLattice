"""Compare data/ with the last snapshot and write a weekly report.

Usage: python3 report.py            -> write reports/YYYY-MM-DD.md and update state/snapshot.json
       python3 report.py --baseline -> save only the snapshot (no report)
"""
import json, sys
from datetime import date
from pathlib import Path

from build import configure_stdout, load, notice_days, project_meta, visible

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


def snapshot_row(value):
    """Return a snapshot entry's deadline and display fields."""
    if isinstance(value, dict):
        return value.get("deadline"), value
    return value, None


def report_title():
    """Build the report title from the project name and the active profile."""
    p = project_meta()
    focus = p["eyebrow"].split("·", 1)[-1].strip()
    return f"{p['title']} weekly report ({focus})"


def main():
    configure_stdout()
    rows, today = load(), date.today()
    snap_now = {key(r): {
        "deadline": r["deadline"], "foundation": r.get("foundation", ""),
        "program": r.get("program", ""), "category": r.get("category", ""),
        "link": r.get("link", ""),
    } for r in rows}
    shown, hidden = visible(rows)
    active = set(project_meta()["active_categories"])
    SNAP.parent.mkdir(exist_ok=True)
    if "--baseline" in sys.argv:
        SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1), encoding="utf-8")
        print(f"Snapshot saved ({len(rows)} listings).")
        return
    prev = json.loads(SNAP.read_text(encoding="utf-8")) if SNAP.exists() else {}
    # First scan: everything is new, so summarise instead of listing every listing as NEW.
    first = not prev

    new = [] if first else [r for r in shown if key(r) not in prev]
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
    changed = [r for r in shown if key(r) in prev and r["deadline"] and
               snapshot_row(prev[key(r)])[0] != r["deadline"]]
    upcoming = [r for r in shown if r["deadline"] and (date.fromisoformat(r["deadline"]) - today).days <= NOTICE_DAYS]

    def removed_line(k):
        _, details = snapshot_row(prev[k])
        if not details:
            return f"- {k}"
        return f"- **{details.get('foundation', '')} – {details.get('program', '')}** [{details.get('category', '')}] · {details.get('link', '')}"

    out = [f"# {report_title()} · {today.isoformat()}", "",
           *([f"{len(hidden)} listings hidden by your profile (grant types: {', '.join(dict.fromkeys(r['category'] for r in hidden))}).", ""] if hidden else []),
           f"{len(shown)} listings in total · {sum(1 for r in shown if r['deadline'])} with a known deadline", "",
           f"## Deadlines within {NOTICE_DAYS} days ({len(upcoming)})", *map(line, upcoming), "",
           *([f"## First scan: {len(shown)} listings found", "Open `dashboard.html` to see them all.", ""] if first else
             [f"## New listings since the last scan ({len(new)})", *map(line, new), ""]),
           f"## Removed since the last scan ({len(removed_keys)})", *[removed_line(k) for k in removed_keys], "",
           f"## Deadline removed ({len(removed_deadline)})",
           *[line(r) + f" (previously: {previous})" for r, previous in removed_deadline], "",
           f"## New or changed deadlines ({len(changed)})",
           *[line(r) + f" (previously: {snapshot_row(prev[key(r)])[0] or 'none'})" for r in changed], ""]
    report = ROOT / "reports" / f"{today.isoformat()}.md"
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(out), encoding="utf-8")
    (ROOT / "state" / "last_scan.json").write_text(json.dumps({
        "date": today.isoformat(), "new": [key(r) for r in new],
        "changed": {key(r): snapshot_row(prev[key(r)])[0] for r in changed},
        "removed": removed_keys}, ensure_ascii=False, indent=1), encoding="utf-8")
    SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n".join(out))
    print(f"\nReport saved: {report}")


if __name__ == "__main__":
    main()
