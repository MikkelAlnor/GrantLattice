"""Samler data/*.json og bygger fondsoversigt.html (selvstændigt dashboard) + fonde.csv."""
import csv, json, re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
TODAY = date.today()

# ---------------------------------------------------------------- projektopsætning
PROJEKT = {
    "titel": "Udlandsophold & ph.d.-midler",
    "eyebrow": "For ph.d.-studerende · naturvidenskab, biokemi & molekylærbiologi",
    "undertitel": "Legater og fonde til forskningsophold i udlandet, konferencer, kurser og selve ph.d.-projektet – "
                  "danske, nordiske, europæiske og internationale ordninger samt SDU-interne puljer.",
    "hint": 'Ret ved at skrive i OpenCode, fx "søg kun efter ophold i USA"',
    "kategorier": [
        ["Udlandsophold", "#2563eb", "Forskningsophold eller udveksling i et udenlandsk laboratorium, typisk 1–12 måneder. "
                                     "Dækker rejse, bolig og ekstra leveomkostninger."],
        ["Konference/rejse", "#d97706", "Deltagelse i konferencer og møder samt kortere rejser og laboratoriebesøg (dage til få uger)."],
        ["Kursus/sommerskole", "#0891b2", "Kursusgebyr, rejse og ophold til ph.d.-kurser, workshops, sommerskoler og training schools."],
        ["Ph.d.-stipendium", "#7c3aed", "Finansiering af selve ph.d.-forløbet (løn/stipendium). Søges af den studerende eller vejlederen."],
        ["Driftsmidler", "#059669", "Midler til ph.d.-projektets drift: forbrugsvarer, analyser, adgang til faciliteter og mindre udstyr."],
        ["Andet", "#64748b", "Priser, netværk og ordninger, der ikke passer i de øvrige kategorier."],
    ],
    "profil_felter": [["Fagområder", "Fagområder"], ["Planlagt ophold", "Planlagt ophold"], ["Destinationer", "Destinationer"], ["Støttetyper", "Støttetyper"],
                      ["Opholdslængde", "Opholdslængde"], ["Søgebredde", "Søgebredde"]],
}
CATS = [c[0] for c in PROJEKT["kategorier"]]

# region udledes af feltet "destination" (første match vinder)
REGIONER = [
    ("Hele verden", r"hele verden|worldwide|alle lande|ethvert land|any country|globalt|ingen begrænsning|frit valg|"
                    r"internationalt|udland|\bverden\b|\bworld\b|hvor som helst|anywhere|nationalitetsbegrænsning|"
                    r"dansk eller udenlandsk|hjemme og i udlandet|efter eget valg"),
    ("USA/Canada", r"\busa\b|amerika|united states|\bus\b|canada|nordamerika"),
    ("Storbritannien", r"storbritannien|\buk\b|united kingdom|england|skotland|britisk|glasgow|london|cambridge|oxford|hinxton"),
    ("Tyskland", r"tyskland|germany|deutschland"),
    ("Frankrig", r"frankrig|france"),
    ("Schweiz", r"schweiz|switzerland"),
    ("Japan", r"japan"),
    ("Kina", r"\bkina\b|china"),
    ("Australien/NZ", r"australien|australia|new zealand|newzealand"),
    ("Øvrige Asien/Mellemøsten", r"asien|asia|korea|indien|india|singapore|taiwan|israel|mellemøsten"),
    ("Norden", r"norden|nordisk|nordic|sverige|sweden|norge|norway|finland|island"),
    ("Europa", r"europa|europe|\beu\b|eu-|erasmus|efta|cost-land|embo-medlemsland|embc|febs|embl|programlande|"
               r"heidelberg|barcelona|grenoble|\brom\b|hamborg|østrig|austria|italien|spanien|holland|belgien|polen"),
    ("Danmark", r"danmark|denmark"),
]


def region(dest):
    d = (dest or "").lower()
    for navn, pat in REGIONER:
        if re.search(pat, d):
            return navn
    return "Uspecificeret"


def norm_cat(c):
    c = (c or "").strip()
    if c in CATS: return c
    l = c.lower()
    if "kursus" in l or "sommerskole" in l or "course" in l or "training" in l or "summer" in l: return "Kursus/sommerskole"
    if "konference" in l or "rejse" in l or "travel" in l or "meeting" in l: return "Konference/rejse"
    if "udland" in l or "ophold" in l or "exchange" in l or "stay" in l or "visit" in l: return "Udlandsophold"
    if "stipend" in l or "fellowship" in l or "ph.d" in l or "phd" in l: return "Ph.d.-stipendium"
    if "drift" in l: return "Driftsmidler"
    return "Andet"


# ---------------------------------------------------------------- fælles logik
def settings():
    """Læser '- **Nøgle:** værdi'-linjer fra indstillinger.md."""
    f = ROOT / "indstillinger.md"
    if not f.exists():
        return {}
    return {m.group(1).strip(): m.group(2).strip()
            for m in re.finditer(r"^- \*\*(.+?):\*\*\s*(.+)$", f.read_text(encoding="utf-8"), re.M)}


def varsel_dage():
    m = re.search(r"\d+", settings().get("Varsel (dage)", ""))
    return int(m.group()) if m else 30


def load():
    rows, seen = [], set()
    for f in sorted((ROOT / "data").glob("*.json")):
        try:
            data = json.loads(f.read_text())
        except Exception as e:
            print("SPRINGER OVER", f.name, e); continue
        for r in data if isinstance(data, list) else []:
            key = (r.get("fond", "").lower().strip(), r.get("program", "").lower().strip())
            if key in seen: continue
            seen.add(key)
            r["kategori"] = norm_cat(r.get("kategori"))
            r["region"] = region(r.get("destination"))
            r["kilde_fil"] = f.stem
            d = r.get("deadline")
            if d and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)) and date.fromisoformat(d) >= TODAY:
                r["deadline"] = d
            else:
                if d: r["deadline_note"] = f"(angivet {d}) " + (r.get("deadline_note") or "")
                r["deadline"] = None
            try: r["beloeb_max_dkk"] = float(r["beloeb_max_dkk"]) if r.get("beloeb_max_dkk") not in (None, "") else None
            except (TypeError, ValueError): r["beloeb_max_dkk"] = None
            rows.append(r)
    rows.sort(key=lambda r: (r["deadline"] is None, r["deadline"] or "", r.get("fond", "")))
    return rows


def main():
    rows = load()
    scan_f = ROOT / "state" / "sidste_scan.json"
    scan = json.loads(scan_f.read_text()) if scan_f.exists() else {"dato": None, "nye": [], "aendrede": {}}
    # tilfoejet.json husker, hvornår hvert opslag første gang kom på listen (slet den ikke)
    tilf_f = ROOT / "tilfoejet.json"
    tilf = json.loads(tilf_f.read_text()) if tilf_f.exists() else {}
    for r in rows:
        k = f"{r.get('fond','').strip().lower()}|{r.get('program','').strip().lower()}"
        r["status"] = "ny" if k in scan["nye"] else "ændret frist" if k in scan["aendrede"] else ""
        if k in scan["aendrede"]:
            r["tidligere_frist"] = scan["aendrede"][k]
        tilf.setdefault(k, TODAY.isoformat())
        r["tilfoejet"] = tilf[k]
    tilf_f.write_text(json.dumps(dict(sorted(tilf.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    s = settings()
    meta = {"bygget": TODAY.isoformat(), "sidste_scan": scan["dato"], "varsel": varsel_dage(), "projekt": PROJEKT,
            "profil": [[label, s.get(k, "")] for k, label in PROJEKT["profil_felter"]]}
    fields = ["status", "tilfoejet", "deadline", "deadline_note", "fond", "program", "kategori", "destination", "region",
              "beloeb_tekst", "beloeb_max_dkk", "varighed", "maalgruppe", "fagomraade", "beskrivelse", "link",
              "kilde_verificeret", "kilde_fil"]
    with open(ROOT / "fonde.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fields, extrasaction="ignore", delimiter=";"); w.writeheader(); w.writerows(rows)
    html = (ROOT / "template.html").read_text().replace("/*DATA*/[]", json.dumps(rows, ensure_ascii=False)) \
        .replace("{{TODAY}}", TODAY.isoformat()).replace("/*META*/{}", json.dumps(meta, ensure_ascii=False))
    (ROOT / "fondsoversigt.html").write_text(html, encoding="utf-8")
    print(len(rows), "opslag;", sum(1 for r in rows if r["deadline"]), "med kendt frist")


if __name__ == "__main__":
    main()
