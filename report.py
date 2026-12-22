"""Sammenligner data/ med sidste snapshot og skriver en ugentlig rapport.

Brug: python3 report.py            -> skriver rapporter/YYYY-MM-DD.md og opdaterer state/snapshot.json
      python3 report.py --baseline -> gemmer kun snapshot (ingen rapport)
"""
import json, sys
from datetime import date
from pathlib import Path

from build import load, varsel_dage

ROOT = Path(__file__).parent
SNAP = ROOT / "state" / "snapshot.json"
VARSEL_DAGE = varsel_dage()  # sættes i indstillinger.md


def key(r):
    return f"{r.get('fond','').strip().lower()}|{r.get('program','').strip().lower()}"


def line(r):
    d = r["deadline"] or "ingen frist"
    beloeb = r.get("beloeb_tekst") or "beløb ukendt"
    dest = f" · 🌍 {r['region']}" if r.get("region") and r["region"] != "Uspecificeret" else ""
    return f"- **{d}** · {r['fond']} – {r['program']} [{r['kategori']}]{dest} · {beloeb} · {r.get('link','')}"


def main():
    rows, today = load(), date.today()
    snap_now = {key(r): r["deadline"] for r in rows}
    SNAP.parent.mkdir(exist_ok=True)
    if "--baseline" in sys.argv or not SNAP.exists():
        SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1))
        print(f"Snapshot gemt ({len(rows)} opslag).")
        if "--baseline" in sys.argv:
            return
        prev = snap_now
    else:
        prev = json.loads(SNAP.read_text())

    nye = [r for r in rows if key(r) not in prev]
    nye_frister = [r for r in rows if key(r) in prev and r["deadline"] and prev[key(r)] != r["deadline"]]
    snart = [r for r in rows if r["deadline"] and (date.fromisoformat(r["deadline"]) - today).days <= VARSEL_DAGE]

    out = [f"# Rapport: udlandsophold & ph.d.-midler {today.isoformat()}", "",
           f"{len(rows)} opslag i alt · {sum(1 for r in rows if r['deadline'])} med kendt frist", "",
           f"## Frist inden for {VARSEL_DAGE} dage ({len(snart)})", *(map(line, snart) or []), "",
           f"## Nye opslag siden sidst ({len(nye)})", *map(line, nye), "",
           f"## Ny eller ændret frist ({len(nye_frister)})",
           *[line(r) + f" (før: {prev[key(r)] or 'ingen'})" for r in nye_frister], ""]
    rap = ROOT / "rapporter" / f"{today.isoformat()}.md"
    rap.parent.mkdir(exist_ok=True)
    rap.write_text("\n".join(out), encoding="utf-8")
    (ROOT / "state" / "sidste_scan.json").write_text(json.dumps({
        "dato": today.isoformat(), "nye": [key(r) for r in nye],
        "aendrede": {key(r): prev[key(r)] for r in nye_frister}}, ensure_ascii=False, indent=1))
    SNAP.write_text(json.dumps(snap_now, ensure_ascii=False, indent=1))
    print("\n".join(out))
    print(f"\nRapport gemt: {rap}")


if __name__ == "__main__":
    main()
