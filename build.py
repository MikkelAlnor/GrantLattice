"""Combine data/*.json into dashboard.html and grants.csv."""
import csv, json, re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parent
TODAY = date.today()
RATES = {"EUR": 7.46, "USD": 6.9, "GBP": 8.6, "CHF": 7.9, "JPY": 0.046}

# ---------------------------------------------------------------- project settings
PROJECT = {
    "title": "GrantLattice",
    "eyebrow": "For PhD students · natural sciences, biochemistry & molecular biology",
    "subtitle": "Grants for research stays abroad, conferences, courses and PhD projects. "
                "Includes Danish, Nordic, European and international programs, plus internal SDU funds.",
    "hint": 'Change the search in OpenCode. Example: "Search only for stays in the USA."',
    "categories": [
        ["Research stay abroad", "#2563eb", "Research or exchange at a laboratory abroad, usually for 1–12 months. "
                                            "Covers travel, accommodation and additional living costs."],
        ["Conference/travel", "#d97706", "Conferences, meetings, short trips and laboratory visits. Duration: days to a few weeks."],
        ["Course/summer school", "#0891b2", "Fees, travel and accommodation for PhD courses, workshops, summer schools and training schools."],
        ["PhD scholarship", "#7c3aed", "Funding for the PhD program, including salary or a stipend. The student or supervisor applies."],
        ["Project costs", "#059669", "Funding for consumables, analyses, access to facilities and small equipment for the PhD project."],
        ["Other", "#64748b", "Awards, networks and programs outside the other categories."],
    ],
    "profile_fields": [["Research fields", "Research fields"], ["Planned stay", "Planned stay"],
                       ["Destinations", "Destinations"], ["Grant types", "Grant types"],
                       ["Stay duration", "Stay duration"], ["Search scope", "Search scope"]],
}
CATS = [c[0] for c in PROJECT["categories"]]


def js_json(obj):
    """Return JSON that is safe to embed in an inline script."""
    return (json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))

# Infer the region from the destination. The first match wins.
REGIONS = [
    ("Worldwide", r"worldwide|any country|all countries|global|internationally|abroad|\bworld\b|anywhere|"
                  r"no nationality restriction|domestic and international|of your choice"),
    ("USA/Canada", r"\busa\b|america|united states|\bus\b|canada"),
    ("United Kingdom", r"\buk\b|united kingdom|england|scotland|british|glasgow|london|cambridge|oxford|hinxton"),
    ("Germany", r"germany"),
    ("France", r"france"),
    ("Switzerland", r"switzerland"),
    ("Japan", r"japan"),
    ("China", r"china"),
    ("Australia/NZ", r"australia|new zealand|newzealand"),
    ("Other Asia/Middle East", r"asia|korea|india|singapore|taiwan|israel|middle east"),
    ("Nordic countries", r"nordic|sweden|norway|finland|iceland"),
    ("Europe", r"europe|\beu\b|eu-|erasmus|efta|cost countr|embo member|embc|febs|embl|program countr|"
               r"heidelberg|barcelona|grenoble|\brome\b|hamburg|austria|italy|spain|netherlands|belgium|poland"),
    ("Denmark", r"denmark|southern denmark"),
]


def region(dest):
    d = (dest or "").lower()
    for name, pattern in REGIONS:
        if re.search(pattern, d):
            return name
    return "Unspecified"


def norm_cat(category):
    category = (category or "").strip()
    if category in CATS: return category
    value = category.lower()
    if any(word in value for word in ("course", "training", "summer")): return "Course/summer school"
    if any(word in value for word in ("conference", "travel", "meeting")): return "Conference/travel"
    if any(word in value for word in ("abroad", "exchange", "stay", "visit")): return "Research stay abroad"
    if any(word in value for word in ("scholarship", "stipend", "fellowship", "phd")): return "PhD scholarship"
    if "project cost" in value or "operating" in value: return "Project costs"
    return "Other"


# ---------------------------------------------------------------- shared logic
def settings_file():
    """Return the private settings file, or the shareable defaults."""
    local = ROOT / "settings.local.md"
    return local if local.exists() else ROOT / "settings.md"


def settings():
    """Read '- **Key:** value' lines from the active settings file."""
    f = settings_file()
    if not f.exists():
        return {}
    return {m.group(1).strip(): m.group(2).strip()
            for m in re.finditer(r"^- \*\*(.+?):\*\*\s*(.+)$", f.read_text(encoding="utf-8"), re.M)}


def project_meta(s=None):
    """Return PROJECT with the header text and active categories taken from the settings."""
    s = settings() if s is None else s
    p = dict(PROJECT)
    fields = re.sub(r"\s*\(.*?\)", "", s.get("Research fields", ""))
    parts = [x.strip() for x in re.split(r",|\band\b", fields) if x.strip()]
    if parts:
        p["eyebrow"] = "For PhD students · " + ", ".join(parts[:3]) + (" and more" if len(parts) > 3 else "")
    uni = re.split(r"\s+[–—-]\s+", s.get("University / faculty", ""))[0].strip()
    if uni.lower().startswith("university"):
        uni = "the " + uni
    internal = next((v for k, v in s.items() if k.lower().startswith("internal")), "yes")
    p["subtitle"] = ("Grants for research stays abroad, conferences, courses and PhD projects. "
                     "Includes Danish, Nordic, European and international programs"
                     + (f", plus internal funds at {uni}." if uni and internal.lower().startswith("y") else "."))
    types = s.get("Grant types", "")
    active = [c for c in CATS if c.lower() in types.lower()]
    p["active_categories"] = active or CATS
    return p


def visible(rows, meta_or_settings=None):
    """Split listings by the active grant-type profile."""
    value = meta_or_settings if meta_or_settings is not None else project_meta()
    active = value.get("active_categories") if "active_categories" in value else project_meta(value)["active_categories"]
    return ([r for r in rows if r.get("category") in active],
            [r for r in rows if r.get("category") not in active])


def notice_days():
    m = re.search(r"\d+", settings().get("Notice (days)", ""))
    return int(m.group()) if m else 30


def configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def schedule(s=None):
    """Return the configured scan schedule, with safe defaults for missing or invalid values."""
    s = settings() if s is None else s
    day = s.get("Scan day", "Monday").strip().capitalize()
    if day not in ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"):
        day = "Monday"
    time = s.get("Scan time", "07:00").strip()
    m = re.fullmatch(r"(\d{2}):(\d{2})", time)
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        time = "07:00"
    tz = s.get("Time zone", "Europe/Copenhagen").strip() or "Europe/Copenhagen"
    return {"day": day, "time": time, "tz": tz}


def scan_meta(s=None, notice=None):
    """Return schedule and deadline settings used by the dashboard."""
    notice = notice_days() if notice is None else notice
    return {"schedule": schedule(s), "rates": RATES, "urgent": min(14, notice), "notice": notice}


def load():
    rows, seen = [], set()
    for f in sorted((ROOT / "data").glob("*.json")):
        try:
            data = json.loads(f.read_text(encoding="utf-8"))
        except Exception as e:
            print("SKIPPING", f.name, e); continue
        for r in data if isinstance(data, list) else []:
            key = (r.get("foundation", "").lower().strip(), r.get("program", "").lower().strip())
            if key in seen: continue
            seen.add(key)
            r["category"] = norm_cat(r.get("category"))
            r["region"] = region(r.get("destination"))
            r["source_file"] = f.stem
            d = r.get("deadline")
            if d and re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(d)) and date.fromisoformat(d) >= TODAY:
                r["deadline"] = d
            else:
                if d: r["deadline_note"] = f"(listed as {d}) " + (r.get("deadline_note") or "")
                r["deadline"] = None
            try: r["amount_max_dkk"] = float(r["amount_max_dkk"]) if r.get("amount_max_dkk") not in (None, "") else None
            except (TypeError, ValueError): r["amount_max_dkk"] = None
            rows.append(r)
    rows.sort(key=lambda r: (r["deadline"] is None, r["deadline"] or "", r.get("foundation", "")))
    return rows


def main():
    configure_stdout()
    rows = load()
    scan_f = ROOT / "state" / "last_scan.json"
    scan = json.loads(scan_f.read_text(encoding="utf-8")) if scan_f.exists() else {"date": None, "new": [], "changed": {}}
    # state/added.json stores the first appearance of each listing. Do not delete it.
    added_f = ROOT / "state" / "added.json"
    legacy = ROOT / "added.json"  # Versions up to 1.0.x kept it in the project folder.
    if legacy.exists() and not added_f.exists():
        added_f.parent.mkdir(exist_ok=True)
        legacy.replace(added_f)
    added = json.loads(added_f.read_text(encoding="utf-8")) if added_f.exists() else {}
    for r in rows:
        k = f"{r.get('foundation','').strip().lower()}|{r.get('program','').strip().lower()}"
        r["status"] = "new" if k in scan["new"] else "changed deadline" if k in scan["changed"] else ""
        if k in scan["changed"]:
            r["previous_deadline"] = scan["changed"][k]
        added.setdefault(k, TODAY.isoformat())
        r["added"] = added[k]
    added_f.parent.mkdir(exist_ok=True)
    added_f.write_text(json.dumps(dict(sorted(added.items())), ensure_ascii=False, indent=1), encoding="utf-8")
    s = settings()
    notice = notice_days()
    meta = {"built": TODAY.isoformat(), "last_scan": scan["date"], **scan_meta(s, notice), "project": project_meta(s),
            "profile": [[label, s.get(k, "")] for k, label in PROJECT["profile_fields"]]}
    fields = ["status", "added", "deadline", "deadline_note", "foundation", "program", "category", "destination", "region",
              "amount_text", "amount_max_dkk", "duration", "eligibility", "research_field", "description", "link",
              "source_verified", "source_file"]
    with open(ROOT / "grants.csv", "w", newline="", encoding="utf-8-sig") as fh:
        w = csv.DictWriter(fh, fields, extrasaction="ignore", delimiter=";"); w.writeheader(); w.writerows(rows)
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    replacements = {"/*DATA*/[]": js_json(rows), "{{TODAY}}": TODAY.isoformat(), "/*META*/{}": js_json(meta)}
    for marker in replacements:
        if marker not in template:
            raise ValueError(f"Template is missing required marker: {marker}")
    html = re.sub("|".join(re.escape(marker) for marker in replacements),
                  lambda match: replacements[match.group(0)], template)
    (ROOT / "dashboard.html").write_text(html, encoding="utf-8")
    print(len(rows), "listings;", sum(1 for r in rows if r["deadline"]), "with a known deadline")


if __name__ == "__main__":
    main()
