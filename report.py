"""Compare data/ with the last snapshot and write a weekly report.

Usage: python3 report.py            -> write reports/YYYY-MM-DD.md and update state/snapshot.json
       python3 report.py --baseline -> save only the snapshot (no report)
"""
import json, sys
from datetime import date
from pathlib import Path

from build import load, notice_days, project_meta, visible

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


def report_title():
    """Build the report title from the project name and the active profile."""
    p = project_meta()
    focus = p["eyebrow"].split("·", 1)[-1].strip()
    return f"{p['title']} weekly report ({focus})"


def main():
    rows, today = load(), date.today()
    snap_now = {key(r): r["deadline"] for r in rows}
    shown, hidden = visible(rows)
    SNAP.parent.mkdir(exist_ok=True)
    if "--baseline" in sys.argv or not SNAP.exists():
        SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1))
        print(f"Snapshot saved ({len(rows)} listings).")
        if "--baseline" in sys.argv:
            return
        prev = snap_now
    else:
        prev = json.loads(SNAP.read_text())

    new = [r for r in shown if key(r) not in prev]
    changed = [r for r in shown if key(r) in prev and r["deadline"] and prev[key(r)] != r["deadline"]]
    upcoming = [r for r in shown if r["deadline"] and (date.fromisoformat(r["deadline"]) - today).days <= NOTICE_DAYS]

    out = [f"# {report_title()} · {today.isoformat()}", "",
           *([f"{len(hidden)} listings hidden by your profile (grant types: {', '.join(dict.fromkeys(r['category'] for r in hidden))}).", ""] if hidden else []),
           f"{len(shown)} listings in total · {sum(1 for r in shown if r['deadline'])} with a known deadline", "",
           f"## Deadlines within {NOTICE_DAYS} days ({len(upcoming)})", *map(line, upcoming), "",
           f"## New listings since the last scan ({len(new)})", *map(line, new), "",
           f"## New or changed deadlines ({len(changed)})",
           *[line(r) + f" (previously: {prev[key(r)] or 'none'})" for r in changed], ""]
    report = ROOT / "reports" / f"{today.isoformat()}.md"
    report.parent.mkdir(exist_ok=True)
    report.write_text("\n".join(out), encoding="utf-8")
    (ROOT / "state" / "last_scan.json").write_text(json.dumps({
        "date": today.isoformat(), "new": [key(r) for r in new],
        "changed": {key(r): prev[key(r)] for r in changed}}, ensure_ascii=False, indent=1))
    SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1))
    print("\n".join(out))
    print(f"\nReport saved: {report}")


if __name__ == "__main__":
    main()
