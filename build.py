"""Combine data/*.json into dashboard.html and grants.csv.

Usage: python3 build.py                     -> build dashboard.html and grants.csv
       python3 build.py --import-marks       -> first merge the newest saved marks file into state/marks.json
       python3 build.py --import-marks PATH  -> first merge the marks file PATH into state/marks.json
       python3 build.py --help               -> show this usage and stop

The Downloads folder is GRANTLATTICE_DOWNLOADS if it is set, else the folder the system names, else ~/Downloads.
"""
import sys
if sys.version_info < (3, 9):
    print("GrantLattice needs Python 3.9 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)
import argparse, csv, fnmatch, io, json, ntpath, os, re, tempfile, time
import calendar
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import countries

ROOT = Path(__file__).resolve().parent
TODAY = date.today()
# The Python command to show in messages. On Windows, python3 is often missing; the py launcher is the safe choice.
PYTHON_CMD = "py" if os.name == "nt" else "python3"
RATES = {"EUR": 7.46, "USD": 6.9, "GBP": 8.6, "CHF": 7.9, "JPY": 0.046}

# ---------------------------------------------------------------- project settings
PROJECT = {
    "title": "GrantLattice",
    # The dashboard header is general: it has nothing from the search profile.
    "eyebrow": "Grant finder for PhD students",
    # Research fields of the active profile. Only the weekly report title uses them.
    "focus": "natural sciences, biochemistry & molecular biology",
    "hint": 'Change the search in OpenCode. Example: "Search only for stays in the USA."',
    "categories": [
        ["Research stay abroad", "#2563eb", "Research or exchange at a laboratory abroad, usually for 1–12 months. "
                                            "Covers travel, accommodation and additional living costs."],
        ["Conference/travel", "#d97706", "Conferences, meetings, short trips and laboratory visits. Duration: days to a few weeks."],
        ["Course/summer school", "#0891b2", "Fees, travel and accommodation for PhD courses, workshops, summer schools and training schools."],
        ["PhD scholarship", "#7c3aed", "Funding for the PhD program, including salary or a stipend. The student or supervisor applies."],
        ["Project costs", "#059669", "Funding for consumables, analyses, access to facilities and small equipment for the PhD project."],
        ["Other", "#737373", "Awards, networks and programs outside the other categories."],
    ],
    "profile_fields": [["Research fields", "Research fields"], ["Planned stay", "Planned stay"],
                       ["Destinations", "Destinations"], ["Grant types", "Grant types"],
                       ["Stay duration", "Stay duration"], ["Search scope", "Search scope"],
                       ["Goal", "Goal"], ["Foundation list", "Foundation list"]],
}
CATS = [c[0] for c in PROJECT["categories"]]
# Shown when the settings file has no such line. Settings files without foundation lists use the standard list.
PROFILE_DEFAULTS = {"Foundation list": "standard"}


# ---------------------------------------------------------------- safe files and text
# A lone UTF-16 surrogate (for example from the JSON escape "\ud800") cannot be encoded as UTF-8.
LONE_SURROGATE = re.compile("[\ud800-\udfff]")


def clean_text(value):
    """Return the value with lone surrogates replaced by U+FFFD, in strings, lists and dicts (keys too)."""
    if isinstance(value, str):
        return LONE_SURROGATE.sub("\ufffd", value)
    if isinstance(value, list):
        return [clean_text(v) for v in value]
    if isinstance(value, dict):
        return {clean_text(k): clean_text(v) for k, v in value.items()}
    return value


# On Windows, Excel, OneDrive or a virus scanner can lock a file for a moment. os.replace() then raises
# PermissionError, so atomic_write() tries again REPLACE_TRIES times, REPLACE_DELAY seconds apart.
REPLACE_TRIES = 5
REPLACE_DELAY = 0.2


def replace_file(tmp, path):
    """os.replace(tmp, path), with a few retries on PermissionError. The last PermissionError is raised."""
    for attempt in range(REPLACE_TRIES):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if attempt == REPLACE_TRIES - 1:
                raise
            time.sleep(REPLACE_DELAY)


def atomic_write(path, content, encoding="utf-8"):
    """Write text or bytes to path atomically: a temp file in the same folder, flush, fsync, then os.replace().

    Text is encoded before the temp file is opened (lone surrogates become U+FFFD), so an encoding problem
    can never leave a half-written or empty file. On any error the temp file is removed and the old file stays.
    If another program locks the file, the replace is tried again a few times (replace_file()).
    """
    path = Path(path)
    data = content if isinstance(content, bytes) else LONE_SURROGATE.sub("\ufffd", content).encode(encoding)
    try:
        mode = path.stat().st_mode & 0o777  # Keep the permissions of the old file.
    except OSError:
        mask = os.umask(0)
        os.umask(mask)
        mode = 0o666 & ~mask
    fd, tmp = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        os.chmod(tmp, mode)
        with os.fdopen(fd, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        replace_file(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


# Terminal control: ESC sequences (CSI, OSC and two-byte), C0/C1 control characters and bidi overrides.
_TERM_ESC = re.compile(r"\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)?|\x1b[@-_]?")
_TERM_CTRL = re.compile("[\x00-\x08\x0b-\x1f\x7f-\x9f\u202a-\u202e\u2066-\u2069]")


def term_safe(value, keep_newlines=True):
    """Return text that is safe to print to a terminal. Without keep_newlines, line breaks and tabs become spaces."""
    s = _TERM_CTRL.sub("", _TERM_ESC.sub("", str(value)))
    return s if keep_newlines else re.sub(r"[\t\n\r\u0085\u2028\u2029]+", " ", s)


_NOT_UTF8 = set()  # Files that read_user_text() has already warned about (one warning per file and run).


def shown_path(path):
    """Return the path for a message: relative to the project folder if it is inside it (for example data/sdu.json)."""
    try:
        return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()
    except (OSError, ValueError, RuntimeError):
        return str(path)


def read_user_text(path):
    """Return the text of a file that a user or an editor may have saved: settings, data/*.json, a marks file.

    UTF-8 is read with or without a BOM (Notepad and Excel add one). Any other file is read as Windows-1252
    ("ANSI" in Windows editors), with a warning on stderr, so a settings file saved as ANSI does not crash the scripts.
    """
    raw = Path(path).read_bytes()
    try:
        return raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        seen = os.path.abspath(str(path))
        if seen not in _NOT_UTF8:
            _NOT_UTF8.add(seen)
            print(term_safe(f"WARNING: {shown_path(path)} is not saved as UTF-8. Save it as UTF-8."), file=sys.stderr)
        return raw.decode("cp1252", errors="replace")


def js_json(obj):
    """Return JSON that is safe to embed in an inline script."""
    return (json.dumps(obj, ensure_ascii=False).replace("<", "\\u003c").replace(">", "\\u003e")
            .replace("&", "\\u0026").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029"))

# The dashboard regions (Worldwide, Denmark, ..., Unspecified). countries.py maps each country to one region.
REGIONS = countries.REGION_NAMES


def region(dest):
    """Return the region for a free text, such as a destination or a place: the countries that it names
    (countries.parse()) give the region (countries.region_of())."""
    return countries.region_of(countries.parse(dest if isinstance(dest, str) else ""))


def listing_countries(r):
    """Return the countries of a listing: its "countries" field, or else the countries that "destination" names.

    Listings from an older scan have no "countries" field. The next scan adds it.
    """
    return countries.tokens(r.get("countries")) or countries.parse(text(r.get("destination")))


def listing_region(r):
    """Return the dashboard region of a listing (see listing_countries() and countries.region_of())."""
    return countries.region_of(listing_countries(r))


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
def settings_file(root=None):
    """Return the private settings file, or the shareable defaults."""
    root = ROOT if root is None else root
    local = root / "settings.local.md"
    return local if local.exists() else root / "settings.md"


# A setting line ('- **Key:** value') and a foundation group line ('- **group** (description): yes').
# validate.py uses the same patterns to check the settings file.
SETTING_LINE = re.compile(r"^- \*\*(.+?):\*\*\s*(.+)$", re.M)
GROUP_LINE = re.compile(r"^- \*\*(\w+)\*\*(?:\s*\(.*?\))?\s*:\s*(yes|no)\b", re.M | re.I)


def settings():
    """Read '- **Key:** value' lines from the active settings file.
    Extra keys: _groups (foundation group -> bool), _include and _exclude (bullet lists)."""
    f = settings_file()
    if not f.exists():
        return {}
    text = read_user_text(f)
    s = {m.group(1).strip(): m.group(2).strip() for m in SETTING_LINE.finditer(text)}
    s["_groups"] = {m.group(1): m.group(2).lower() != "no" for m in GROUP_LINE.finditer(text)}
    for key, head in (("_include", "always include"), ("_exclude", "exclude")):
        m = re.search(r"^##[^\n]*Foundations to " + head + r"[^\n]*\n(.*?)(?=^#|\Z)", text, re.M | re.I | re.S)
        items = [x.strip() for x in re.findall(r"^\s*[-*]\s+(.+?)\s*$", m.group(1), re.M)] if m else []
        s[key] = [x for x in items if x.lower().strip("() ") not in ("none", "")]
    return s


def read_version():
    """Version from the VERSION file ("" if the file is missing)."""
    try:
        return (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def project_meta(s=None):
    """Return PROJECT with the profile focus (for the report title) and the active categories from the settings."""
    s = settings() if s is None else s
    p = dict(PROJECT)
    fields = re.sub(r"\s*\(.*?\)", "", s.get("Research fields", ""))
    parts = [x.strip() for x in re.split(r",|\band\b", fields) if x.strip()]
    if parts:
        p["focus"] = ", ".join(parts[:3]) + (" and more" if len(parts) > 3 else "")
    types = s.get("Grant types", "")
    active = [c for c in CATS if c.lower() in types.lower()]
    p["active_categories"] = active or CATS
    return p


# The European regions. hide_reason() and stay_destination_fits() use them for listings without "countries".
EUROPE = set(countries.EUROPEAN_REGIONS)
LOCAL = {"Nordic countries", "Denmark", "Europe"}
# Words in the Destinations setting that turn the destination filter off.
ALL_PLACES = re.compile(r"\b(worldwide|all|any|anywhere)\b", re.I)
MEMBERSHIP = re.compile(r"member of|membership|members only|\bmembers\b", re.I)


def min_amount(text):
    """Return the minimum amount in DKK from a setting such as 'DKK 10,000', '10000' or 'none'."""
    m = re.search(r"\d[\d.,\s]*", text or "")
    if not m or re.search(r"\bnone\b|\bno\b", text, re.I):
        return None
    n = re.sub(r"[.,\s](?=\d{3}\b)", "", m.group().strip())
    try: return float(n) or None
    except ValueError: return None


def profile_filters(s=None, active=None):
    """Turn the settings into the display filters used by hide_reason().

    places: the countries and areas of the Destinations setting (countries.parse()). regions: their regions.
    Both are empty if the setting has worldwide (or all, any, anywhere) or names no known place.
    """
    s = settings() if s is None else s
    get = lambda prefix, default="": next((v for k, v in s.items() if k.lower().startswith(prefix.lower()) and not k.startswith("_")), default)
    dest = get("Destinations", "worldwide")
    places = set(countries.parse(dest))
    if ALL_PLACES.search(dest) or countries.WORLDWIDE in places:
        places = set()
    regions = {countries.region_of([p]) for p in places}
    return {"active_categories": active or project_meta(s)["active_categories"],
            "groups_off": {g for g, on in (s.get("_groups") or {}).items() if not on},
            "internal": not get("Internal", "yes").lower().startswith("n"),
            "membership": not get("Grants that require membership", "yes").lower().startswith("n"),
            "min_dkk": min_amount(get("Minimum amount")),
            "include": [x.lower() for x in s.get("_include") or []],
            "exclude": [x.lower() for x in s.get("_exclude") or []],
            "regions": regions,
            "places": places}


def hide_reason(r, p):
    """Return why the profile hides a listing, or None. Foundations to always include are never hidden."""
    f = (r.get("foundation") or "").strip().lower()
    match = lambda names: bool(f) and any(n in f or f in n for n in names)
    if match(p.get("include", [])):
        return None
    if r.get("category") not in p["active_categories"]:
        return f"grant type: {r.get('category')}"
    src = r.get("source_file")
    if src in p.get("groups_off", ()):
        return f"group off: {src}"
    if p.get("internal") is False and src == "sdu":
        return "group off: sdu"
    if match(p.get("exclude", [])):
        return "excluded foundation"
    amount = r.get("amount_max_dkk")
    if p.get("min_dkk") and isinstance(amount, (int, float)) and amount < p["min_dkk"]:
        return "below minimum amount"
    if p.get("membership") is False and MEMBERSHIP.search(r.get("eligibility") or ""):
        return "requires membership"
    # A listing with "countries" is compared country by country: Germany in the profile shows a listing for
    # Germany or for "europe", not a listing for Austria. "worldwide" in the listing always fits.
    places = p.get("places") or set()
    own = countries.tokens(r.get("countries"))
    if own:
        if places and not countries.overlap(own, places):
            return f"destination: {r.get('region') or countries.region_of(own)}"
        return None
    # A listing from an older scan has only the region from its destination text, so the regions are compared.
    want = p.get("regions") or set()
    if want:
        reg = r.get("region") or region(r.get("destination") if isinstance(r.get("destination"), str) else "")
        # "Europe" in the profile includes every European country (UK, Switzerland, Nordic countries, ...).
        ok = (reg in want or reg in ("Worldwide", "Unspecified")
              or (reg == "Europe" and want & EUROPE) or (reg in EUROPE and "Europe" in want)
              or (reg in LOCAL and want & LOCAL))
        if not ok:
            return f"destination: {reg}"
    return None


def visible(rows, meta_or_settings=None):
    """Split listings into (shown, hidden) by the profile. Hidden rows stay in the data."""
    v = meta_or_settings
    p = v if v is not None and "active_categories" in v else profile_filters(v)
    shown, hidden = [], []
    for r in rows:
        (hidden if hide_reason(r, p) else shown).append(r)
    return shown, hidden


# ---------------------------------------------------------------- planned stay
MONTH = (r"\b(jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?|"
         r"sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)\.?")
MONTHS = ["jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"]
# "<start month> [year] – <end month> <year>" or "<month> <year>" at the end of the setting.
STAY_DATES = re.compile(r"(?:" + MONTH + r"\s*(\d{4})?\s*(?:–|—|-|\bto\b)\s*)?" + MONTH + r"\s+(\d{4})\s*$", re.I)


def parse_stay(text):
    """Parse the 'Planned stay' setting. Return {place, start, end, region} or None.

    Format (SETUP.md): '<country or city>, <start month year>–<end month year>'.
    The separator can be an en dash, a hyphen or 'to'. Months are English names or abbreviations.
    A single month ('USA, March 2027') is a stay of one month. 'March–June 2027' uses the end year for both months.
    start is the first day of the start month, end is the last day of the end month (YYYY-MM-DD).
    '(not specified)', text without dates and an end before the start give None.
    """
    t = re.sub(r"\s*\([^)]*\)\s*$", "", (text or "").strip())  # a note in brackets at the end
    m = STAY_DATES.search(t)
    if not m:
        return None
    m1, y1, m2, y2 = m.groups()
    end_month, end_year = MONTHS.index(m2[:3].lower()) + 1, int(y2)
    if m1:
        start_month = MONTHS.index(m1[:3].lower()) + 1
        start_year = int(y1) if y1 else end_year - (start_month > end_month)
    else:
        start_month, start_year = end_month, end_year
    start = date(start_year, start_month, 1)
    end = date(end_year, end_month, calendar.monthrange(end_year, end_month)[1])
    if end < start:
        return None
    place = re.sub(r"\s*\b(from|in|during)$", "", t[:m.start()].strip(" ,;:–—-"), flags=re.I).strip(" ,;:")
    return {"place": place, "start": start.isoformat(), "end": end.isoformat(), "region": region(place)}


def stay_destination_fits(r, stay):
    """Return True if the listing's destination fits the place of the planned stay.

    It fits if the destination is empty or worldwide, or if a part of the place (for example 'Boston' or
    'USA' in 'Boston, USA') is in the destination. A stay without a place fits every destination.
    Else, for a listing with "countries": it fits if a country of the place is in the list, or in an area
    in the list (a stay in Germany fits ["europe"]).
    Else, for a listing from an older scan: it fits if the regions match. A European listing fits a stay
    in any European country, and a stay in 'Europe' fits a listing in any European country.
    """
    dest = r.get("destination") if isinstance(r.get("destination"), str) else ""
    own = countries.tokens(r.get("countries"))
    reg = None if own else r.get("region") or region(dest)
    if not dest.strip() or countries.WORLDWIDE in own or reg == "Worldwide":
        return True
    parts = [p.strip().lower() for p in re.split(r",|/|;", stay.get("place") or "") if len(p.strip()) > 1]
    if not parts:
        return True
    if any(re.search(r"\b" + re.escape(p) + r"\b", dest.lower()) for p in parts):
        return True
    if own:
        place = countries.parse(stay.get("place") or "")
        return bool(place) and countries.overlap(own, place)
    want = stay.get("region") or "Unspecified"
    return want != "Unspecified" and (reg == want or (reg == "Europe" and want in EUROPE)
                                      or (want == "Europe" and reg in EUROPE))


def stay_last_date(r, stay):
    """Return the last day to apply as a date, or None if it is not known.

    The next deadline is used if there is one (load() computes it for recurring listings).
    Rolling listings with lead_time_days use the stay start minus lead_time_days.
    Per-event listings have no single date, so they give None.
    """
    if r.get("deadline_type") == "per-event":
        return None
    if r.get("deadline"):
        try: return date.fromisoformat(r["deadline"])
        except (TypeError, ValueError): return None
    days = r.get("lead_time_days")
    if r.get("deadline_type") == "rolling" and isinstance(days, int) and not isinstance(days, bool) and days > 0:
        return date.fromisoformat(stay["start"]) - timedelta(days=days)
    return None


def stay_fit(r, stay, today=None):
    """Return how a listing fits the planned stay: "fits", "too_late", "unknown" or None.

    None: there is no stay, or the destination does not fit (stay_destination_fits()).
    "fits": the last day to apply (stay_last_date()) is today or later and on or before the stay start.
    "too_late": the last day to apply is after the stay start. For rolling listings: today is after
    the stay start minus lead_time_days.
    "unknown": there is no usable date (no deadline, rolling without lead_time_days, per-event).
    The fit never hides a listing.
    """
    if not stay or not stay_destination_fits(r, stay):
        return None
    today = today or TODAY
    last = stay_last_date(r, stay)
    if last is None:
        return "unknown"
    if last > date.fromisoformat(stay["start"]):
        return "too_late"
    if last >= today:
        return "fits"
    # A rolling date before today is too late. A fixed deadline before today has passed and the next one is unknown.
    return "too_late" if r.get("deadline_type") == "rolling" and not r.get("deadline") else "unknown"


def due_date(r, stay=None, today=None):
    """Return the date to apply by (YYYY-MM-DD) that the dashboard and the report show and count, or None.

    This is the listing's deadline (load() also sets it for recurring listings). A rolling listing without a
    deadline that fits the planned stay (stay_fit() is "fits") uses the stay start minus lead_time_days.
    main() writes that date into the dashboard data as "stay_deadline".
    """
    if r.get("deadline"):
        return r["deadline"]
    if stay and r.get("deadline_type") == "rolling" and stay_fit(r, stay, today) == "fits":
        return stay_last_date(r, stay).isoformat()
    return None


def due_within(rows, days, stay=None, today=None):
    """Return the rows whose due date (due_date()) is today or at most `days` days later, soonest first."""
    today = today or TODAY
    found = []
    for r in rows:
        due = due_date(r, stay, today)
        if due and 0 <= (date.fromisoformat(due) - today).days <= days:
            found.append((due, r))
    return [r for _, r in sorted(found, key=lambda x: x[0])]


def notice_days(s=None):
    s = settings() if s is None else s
    m = re.search(r"\d+", s.get("Notice (days)", ""))
    return int(m.group()) if m else 30


def configure_stdout():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


DEFAULT_TZ = "Europe/Copenhagen"
# Used only when the time zone database is missing (for example Windows without the tzdata package).
TZ_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_+-]*(?:/[A-Za-z0-9_+-]+)*")


@lru_cache(maxsize=1)
def known_time_zones():
    """Return the set of IANA time zone names, or an empty set if Python has no time zone database."""
    try:
        import zoneinfo
        return frozenset(zoneinfo.available_timezones())
    except Exception:  # A broken time zone path can raise. Without tzdata (Windows) the set is empty.
        return frozenset()


def valid_time_zone(name):
    """True for a known IANA name. Without a time zone database: a name like Europe/Copenhagen (TZ_NAME)."""
    if not isinstance(name, str) or not name or len(name) > 64:
        return False
    known = known_time_zones()
    return name in known if known else bool(TZ_NAME.fullmatch(name))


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
    # The dashboard shows the time zone. Only real zone names are used (validate.check_settings() warns).
    tz = s.get("Time zone", DEFAULT_TZ).strip() or DEFAULT_TZ
    if not valid_time_zone(tz):
        tz = DEFAULT_TZ
    return {"day": day, "time": time, "tz": tz}


def scan_meta(s=None, notice=None):
    """Return schedule and deadline settings used by the dashboard."""
    notice = notice_days() if notice is None else notice
    return {"schedule": schedule(s), "rates": RATES, "urgent": min(14, notice), "notice": notice}


def read_state(path, default, what):
    """Read a state file. If it is corrupt, warn and return the default value."""
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        name = path.name if path.parent.name == "state" else f"{path.parent.name}/{path.name}"
        print(f"WARNING: state/{name} is damaged ({e}). It is ignored; {what}.")
        return default


LINK_STATES = ("ok", "broken", "check")


def link_states():
    """Return {url: status} from state/links.json ({} if the file is missing or invalid). check_links.py writes it."""
    data = read_state(ROOT / "state" / "links.json", None, "the dashboard shows no link status")
    links = data.get("links") if isinstance(data, dict) else None
    if not isinstance(links, dict):
        if data is not None:
            print("WARNING: state/links.json is not a valid link check file. It is ignored. "
                  "Run python3 check_links.py to make a new one.")
        return {}
    return {u: e["status"] for u, e in links.items() if isinstance(e, dict) and e.get("status") in LINK_STATES}


def text(value):
    return value if isinstance(value, str) else ""


def load():
    rows, seen = [], {}
    for f in sorted((ROOT / "data").glob("*.json")):
        try:
            # clean_text(): text that validate.py rejects (lone surrogates) must not crash the writes below.
            data = clean_text(json.loads(read_user_text(f)))
        except (ValueError, OSError) as e:
            print(term_safe(f"WARNING: data/{f.name} could not be read (it is not valid JSON: {e}). "
                            "Its listings are left out. Run python3 validate.py for details."))
            continue
        for r in data if isinstance(data, list) else []:
            if not isinstance(r, dict): continue
            r["foundation"], r["program"] = text(r.get("foundation")), text(r.get("program"))
            key = (r["foundation"].lower().strip(), r["program"].lower().strip())
            if key in seen:
                name = term_safe(f"{r['foundation']} - {r['program']}", keep_newlines=False)
                if seen[key] == f.name:
                    print(term_safe(f"WARNING: {name} appears twice in data/{f.name}. The second copy is left out."))
                else:
                    print(term_safe(f"WARNING: {name} is in both data/{seen[key]} and data/{f.name}. "
                                    f"The copy in data/{f.name} is left out."))
                continue
            seen[key] = f.name
            r["category"] = norm_cat(r.get("category"))
            r["region"] = listing_region(r)
            r["source_file"] = f.stem
            d = r.get("deadline")
            try: ok = isinstance(d, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2}", d) and date.fromisoformat(d) >= TODAY
            except ValueError: ok = False
            if ok:
                r["deadline"] = d
            else:
                if d: r["deadline_note"] = f"(listed as {d}) " + (r.get("deadline_note") or "")
                r["deadline"] = None
            apply_schedule(r)
            try: r["amount_max_dkk"] = float(r["amount_max_dkk"]) if r.get("amount_max_dkk") not in (None, "") else None
            except (TypeError, ValueError): r["amount_max_dkk"] = None
            rows.append(r)
    rows.sort(key=lambda r: (r["deadline"] is None, r["deadline"] or "", r["foundation"]))
    return rows


def next_occurrence(recurrence, today):
    """Return the first date on or after today for a list of 'MM-DD' strings (None if none is valid).

    '02-29' counts as 28 Feb in years that are not leap years.
    """
    best = None
    for md in recurrence if isinstance(recurrence, list) else []:
        try:
            month, day = int(md[:2]), int(md[3:5])
            if not re.fullmatch(r"\d{2}-\d{2}", md): continue
            for year in (today.year, today.year + 1):
                try: c = date(year, month, day)
                except ValueError: c = date(year, month, 28) if (month, day) == (2, 29) else None
                if c and c >= today and (best is None or c < best): best = c; break
        except (TypeError, ValueError):
            continue
    return best.isoformat() if best else None


def apply_schedule(r, today=None):
    """Add computed deadline fields. The data file keeps its original values."""
    today = today or TODAY
    kind = r.get("deadline_type")
    if kind == "recurring" and not r.get("deadline"):
        nxt = next_occurrence(r.get("recurrence"), today)
        if nxt: r["deadline"], r["deadline_computed"] = nxt, True
    elif kind == "rolling" and not r.get("deadline"):
        days = r.get("lead_time_days")
        r["deadline_rule"] = "Rolling · apply " + (f"at least {days} days before departure"
                             if isinstance(days, int) and not isinstance(days, bool) and days > 0 else "any time")
    elif kind == "per-event" and not r.get("deadline"):
        r["deadline_rule"] = "Each event has its own deadline"


def csv_safe(v):
    """Prefix text that a spreadsheet could run as a formula, also after leading spaces. Numbers stay numbers."""
    if isinstance(v, str) and (v[:1] in ("=", "+", "-", "@", "\t", "\r") or v.lstrip()[:1] in ("=", "+", "-", "@")):
        return "'" + v
    return v


def csv_cell(v):
    """Return a value for grants.csv: csv_safe(), and a whole number such as 14920.0 as 14920."""
    if isinstance(v, float) and v.is_integer():
        return int(v)
    return csv_safe(v)


MARK_NAMES = ("interested", "applied", "skip")


MARKS_PATTERN = "grantlattice-marks*.json"  # Browsers add " (1)", "-2" and similar to a second download.


MARKS_MAX_BYTES = 1_000_000  # A marks file with thousands of notes is still far below this.
NOTE_MAX = 5000  # The dashboard keeps the same limit (template.html, setNote()).
MARK_KEY_MAX = 1000
BAD_KEYS = ("__proto__", "constructor", "prototype")
CONTROL = re.compile(r"[\x00-\x1f\x7f]")


def valid_mark_key(k):
    """True for a listing key as the dashboard makes it: 'foundation|program' (lower case, see main())."""
    return (isinstance(k, str) and "|" in k and len(k) <= MARK_KEY_MAX and k not in BAD_KEYS
            and not CONTROL.search(k) and not LONE_SURROGATE.search(k))


def valid_mark_day(value, today=None):
    """True for a real date 'YYYY-MM-DD' that is not later than tomorrow.

    A date in the future would win every merge (the newer date wins) and so override the user's marks for ever.
    """
    if not isinstance(value, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", value):
        return False
    try:
        day = date.fromisoformat(value)
    except ValueError:
        return False
    today = today or max(TODAY, date.today())
    return day <= today + timedelta(days=1)


def read_marks(f):
    """Return the 'marks' object of a marks file. Raise an exception if the file is not a valid marks file.

    The dashboard writes {"version": 1, "marks": {key: {"mark", "note", "updated"}}}.
    Notes longer than NOTE_MAX characters are cut, like in the dashboard.
    """
    size = f.stat().st_size
    if size > MARKS_MAX_BYTES:
        raise ValueError(f"the file is too large ({size:,} bytes; the limit is {MARKS_MAX_BYTES:,})")
    data = json.loads(read_user_text(f))
    marks = data.get("marks") if isinstance(data, dict) else None
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(marks, dict):
        raise ValueError("expected {\"version\": 1, \"marks\": {...}}")
    out = {}
    for k, e in marks.items():
        shown = term_safe(k, keep_newlines=False)[:80]
        if not valid_mark_key(k):
            raise ValueError(f"invalid listing key: {shown}")
        if not isinstance(e, dict) or e.get("mark") not in MARK_NAMES + (None,) \
                or not isinstance(e.get("note", ""), str) or LONE_SURROGATE.search(e.get("note", "")) \
                or not valid_mark_day(e.get("updated")):
            raise ValueError(f"invalid entry: {shown}")
        out[k] = {"mark": e.get("mark"), "note": e.get("note", "")[:NOTE_MAX], "updated": e["updated"]}
    return out


def saved_marks(warn=True):
    """Return the 'marks' object of state/marks.json ({} if the file is missing or invalid)."""
    f = ROOT / "state" / "marks.json"
    if not f.exists():
        return {}
    try:
        marks = read_marks(f)
    except Exception as e:
        if warn:
            print(f"WARNING: state/marks.json is not a valid marks file ({e}). Ignoring it. "
                  "Save a new one with 'Save my marks' in the dashboard.")
        return {}
    return marks


# Windows keeps the Downloads folder in the registry; the user can move it, for example to OneDrive.
SHELL_FOLDERS_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders"
DOWNLOADS_GUID = "{374DE290-123F-4565-9164-39C4925E467B}"


def windows_downloads():
    """Return the Downloads folder from the Windows registry, or None if it cannot be read."""
    try:
        import winreg  # Only on Windows.
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, SHELL_FOLDERS_KEY) as key:
            value = winreg.QueryValueEx(key, DOWNLOADS_GUID)[0]
        # The value is often "%USERPROFILE%\Downloads". ntpath.expandvars() is os.path.expandvars() on Windows.
        value = ntpath.expandvars(str(value)).strip()
        return Path(value) if value else None
    except Exception:
        return None


def xdg_downloads():
    """Return XDG_DOWNLOAD_DIR from user-dirs.dirs (Linux), or None. The folder can have a local name.

    The file is $XDG_CONFIG_HOME/user-dirs.dirs (default ~/.config/user-dirs.dirs) with lines such as
    XDG_DOWNLOAD_DIR="$HOME/Hentede filer". A value of "$HOME/" alone means: no download folder.
    """
    config = os.environ.get("XDG_CONFIG_HOME", "")
    config = Path(config) if os.path.isabs(config) else Path.home() / ".config"
    try:
        text = (config / "user-dirs.dirs").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None
    found = None
    for line in text.splitlines():
        m = re.match(r'\s*XDG_DOWNLOAD_DIR\s*=\s*"((?:[^"\\]|\\.)*)"\s*(?:#.*)?$', line)
        if not m:
            continue
        value = re.sub(r"\\(.)", r"\1", m.group(1))  # The file uses shell quoting.
        home = re.match(r"\$(?:HOME|\{HOME\})(?=/|$)/*", value)
        if home:
            rest = value[home.end():]
            found = Path.home() / rest if rest.strip("/") else None
        else:
            found = Path(value) if value.startswith("/") else None
    return found


def downloads_folder(platform=None):
    """Return the browser's download folder.

    Order: GRANTLATTICE_DOWNLOADS if it is set; then the folder that the system names (Windows: the registry,
    Linux and other systems except macOS: XDG_DOWNLOAD_DIR) if it exists; then ~/Downloads.
    """
    env = os.environ.get("GRANTLATTICE_DOWNLOADS", "").strip()
    if env:
        return Path(env).expanduser()
    platform = sys.platform if platform is None else platform
    system = windows_downloads() if platform == "win32" else None if platform == "darwin" else xdg_downloads()
    if system is not None and system.is_dir():
        return system
    return Path.home() / "Downloads"


def find_marks_file(now=None, unreadable=None):
    """Return the newest grantlattice-marks*.json in the download folder or the project folder (None if there is none).

    Files with a modification time in the future are ignored: such a file would always count as the newest.
    A folder that exists but cannot be listed is added to the list `unreadable` as (folder, error). Path.glob()
    would hide that error, for example when macOS does not allow OpenCode to read the Downloads folder.
    """
    limit = (time.time() if now is None else now) + 300  # 5 minutes for clock differences (network folders)
    found = []
    for folder in (downloads_folder(), ROOT):
        try:
            names = os.listdir(folder)
        except (FileNotFoundError, NotADirectoryError):
            continue
        except OSError as e:
            if unreadable is not None:
                unreadable.append((folder, e))
            continue
        for name in sorted(names):
            if not fnmatch.fnmatch(name, MARKS_PATTERN):
                continue
            f = folder / name
            try:
                if f.is_file() and f.stat().st_mtime <= limit:
                    found.append(f)
                elif f.is_file():
                    print(term_safe(f"WARNING: {f} has a modification time in the future. It is ignored."))
            except OSError:
                continue
    return max(found, key=lambda f: (f.stat().st_mtime, f.name)) if found else None


def unreadable_message(folder, error, platform=None):
    """Return the message for a folder that find_marks_file() could not list."""
    if folder == ROOT:
        return f"WARNING: The GrantLattice folder ({folder}) could not be read ({error})."
    if isinstance(error, PermissionError):
        mac = (" On a Mac, allow it: System Settings → Privacy & Security → Files and Folders → OpenCode → Downloads."
               if (sys.platform if platform is None else platform) == "darwin" else "")
        return (f"OpenCode is not allowed to read your Downloads folder ({folder}).{mac} "
                "Or move the saved marks file into the GrantLattice folder and try again.")
    return (f"WARNING: Your Downloads folder ({folder}) could not be read ({error}). "
            "Move the saved marks file into the GrantLattice folder and try again.")


def merge_marks(old, new):
    """Merge new marks into old marks. Return (merged, added, updated, unchanged).

    For each listing key, the entry with the newer 'updated' date wins. If the dates are equal, the new entry wins.
    Entries that are only in the old marks stay.
    """
    merged, added, updated, unchanged = dict(old), 0, 0, 0
    for k, e in new.items():
        if k not in old:
            merged[k] = e
            added += 1
        elif e != old[k] and str(e["updated"]) >= str(old[k]["updated"]):
            merged[k] = e
            updated += 1
        else:
            unchanged += 1
    return merged, added, updated, unchanged


def import_marks(path=None):
    """Merge a saved marks file into state/marks.json. Without a path, use find_marks_file().

    Before the write, the old state/marks.json is copied to state/marks.backup.json.
    A missing or invalid file gives a message and changes nothing.
    """
    if path is None:
        unreadable = []
        path = find_marks_file(unreadable=unreadable)
        for folder, error in unreadable:
            print(term_safe(unreadable_message(folder, error)))
        if path is None:
            blocked = [folder for folder, _ in unreadable]
            searched = [str(folder) for folder in (downloads_folder(), ROOT) if folder not in blocked]
            text = f"No saved marks file found in {' or '.join(searched)}. " if searched else "No saved marks file found. "
            if not blocked:
                text += "Click 'Save my marks' in the dashboard, then try again. "
            print(term_safe(text + "If your browser saved the file in another folder, put it in the GrantLattice "
                                   f"folder, or run: {PYTHON_CMD} build.py --import-marks PATH"))
            return
    elif not path.is_file():
        print(f"WARNING: {path} does not exist. No marks were imported.")
        return
    try:
        new = read_marks(path)
    except Exception as e:
        print(term_safe(f"WARNING: {path} is not a valid marks file ({e}). No marks were imported."))
        return
    target = ROOT / "state" / "marks.json"
    # Show which file is used before anything changes, so an unexpected file is easy to notice.
    print(term_safe(f"Marks file: {path} ({len(new)} {'entry' if len(new) == 1 else 'entries'})"))
    merged, added, updated, unchanged = merge_marks(saved_marks(), new)
    print(f"{added} {'entry' if added == 1 else 'entries'} added, {updated} updated, {unchanged} unchanged.")
    if not added and not updated:
        print("state/marks.json did not change.")
        return
    target.parent.mkdir(exist_ok=True)
    if target.exists():
        atomic_write(target.with_name("marks.backup.json"), target.read_bytes())
        print("The old marks are in state/marks.backup.json.")
    atomic_write(target, json.dumps({"version": 1, "exported": TODAY.isoformat(), "marks": merged},
                                    ensure_ascii=False, indent=1))
    print("Saved: state/marks.json")


def parse_args(argv=None):
    """Parse the command line. --help prints the usage and exits with 0; an unknown argument exits with 2."""
    parser = argparse.ArgumentParser(
        prog="build.py", description="Combine data/*.json into dashboard.html and grants.csv.",
        allow_abbrev=False)  # Only the full option name works, so --import is an error (exit code 2).
    parser.add_argument(
        "--import-marks", nargs="?", const="", metavar="PATH",
        help="first merge a saved marks file into state/marks.json: the file PATH, or without PATH the newest "
             "grantlattice-marks*.json in the Downloads folder or the GrantLattice folder")
    return parser.parse_args(argv)


def import_marks_arg(argv):
    """Return (True, path or None) if argv has --import-marks [PATH] or --import-marks=PATH, else (False, None).

    Other arguments are not allowed: argparse prints a message and exits with 2.
    """
    value = parse_args(argv).import_marks
    if value is None:
        return False, None
    return True, (Path(value).expanduser() if value else None)


def main(argv=None):
    """Build dashboard.html and grants.csv. argv: the command line without the program name (None: no arguments)."""
    configure_stdout()
    wanted, path = import_marks_arg(list(argv or []))
    if wanted:
        import_marks(path)
    import validate
    # validate.validate() checks only the data. The settings check is separate, so these warnings show once.
    for warning in validate.check_settings(ROOT):
        print(term_safe(f"SETTINGS WARNING: {warning}"), file=sys.stderr)
    errors, _ = validate.validate(ROOT)
    if errors:
        print("The data has problems, so the dashboard was not built:")
        for error in errors:
            print("  -", term_safe(error))
        print(f"Fix the data, then run {PYTHON_CMD} build.py again.")
        sys.exit(1)
    rows = load()
    scan_f = ROOT / "state" / "last_scan.json"
    scan = read_state(scan_f, None, "this scan's new and changed marks are missing")
    if not isinstance(scan, dict):
        scan = {}
    scan = {"date": scan.get("date"), "new": scan.get("new") or [], "changed": scan.get("changed") or {}}
    # state/added.json stores the first appearance of each listing. Do not delete it.
    added_f = ROOT / "state" / "added.json"
    legacy = ROOT / "added.json"  # Versions up to 1.0.x kept it in the project folder.
    if legacy.exists() and not added_f.exists():
        added_f.parent.mkdir(exist_ok=True)
        legacy.replace(added_f)
    added = {}
    if added_f.exists():
        try:
            added = json.loads(added_f.read_text(encoding="utf-8"))
            if not isinstance(added, dict): raise ValueError("it is not a JSON object")
        except ValueError as e:
            backup = added_f.with_name(f"added.json.corrupt-{TODAY.strftime('%Y%m%d')}")
            added_f.replace(backup)
            added = {}
            print(f"WARNING: state/added.json is damaged ({e}). It was renamed to state/{backup.name}. "
                  "The 'added' dates start fresh.")
    for r in rows:
        k = f"{r.get('foundation','').strip().lower()}|{r.get('program','').strip().lower()}"
        r["status"] = "new" if k in scan["new"] else "changed deadline" if k in scan["changed"] else ""
        if k in scan["changed"]:
            r["previous_deadline"] = scan["changed"][k]
        added.setdefault(k, TODAY.isoformat())
        r["added"] = added[k]
    added_f.parent.mkdir(exist_ok=True)
    atomic_write(added_f, json.dumps(dict(sorted(added.items())), ensure_ascii=False, indent=1))
    links = link_states()
    for r in rows:
        if links.get(text(r.get("link"))):
            r["link_status"] = links[r["link"]]
    s = settings()
    notice = notice_days()
    pf = profile_filters(s)
    for r in rows:
        why = hide_reason(r, pf)
        if why: r["hidden"] = why
    stay = parse_stay(s.get("Planned stay"))
    if stay:  # Without a planned stay, the listings get no stay_fit field.
        for r in rows:
            r["stay_fit"] = stay_fit(r, stay)
            due = due_date(r, stay)
            if due and not r["deadline"]:  # A rolling listing: the last day to apply for the stay (due_date()).
                r["stay_deadline"] = due
    meta = {"version": read_version(), "built": TODAY.isoformat(), "last_scan": scan["date"], **scan_meta(s, notice), "project": project_meta(s),
            "profile": [[label, s.get(k) or PROFILE_DEFAULTS.get(k, "")] for k, label in PROJECT["profile_fields"]]}
    if stay:
        meta["stay"] = stay
    marks = saved_marks()
    if marks:
        meta["saved_marks"] = marks
    fields = ["status", "added", "deadline", "deadline_note", "foundation", "program", "category", "destination", "region",
              "deadline_rule", "amount_text", "amount_max_dkk", "duration", "eligibility", "research_field", "description", "link",
              "source_verified", "source_file"]
    buf = io.StringIO(newline="")
    w = csv.DictWriter(buf, fields, extrasaction="ignore", delimiter=";"); w.writeheader(); w.writerows({k: csv_cell(v) for k, v in r.items()} for r in rows)
    template = (ROOT / "template.html").read_text(encoding="utf-8")
    replacements = {"/*DATA*/[]": js_json(rows), "{{TODAY}}": TODAY.isoformat(), "/*META*/{}": js_json(meta)}
    for marker in replacements:
        if marker not in template:
            raise ValueError(f"Template is missing required marker: {marker}")
    html = re.sub("|".join(re.escape(marker) for marker in replacements),
                  lambda match: replacements[match.group(0)], template)
    # The dashboard first: on Windows, Excel locks grants.csv while it is open, and the dashboard must not wait for that.
    atomic_write(ROOT / "dashboard.html", html)
    try:
        atomic_write(ROOT / "grants.csv", buf.getvalue(), encoding="utf-8-sig")
    except PermissionError:
        print("WARNING: grants.csv is open in another program (Excel?), so it was not updated. "
              "Close it and write 'Rebuild the dashboard.' The dashboard is up to date.")
    print(f"{len(rows)} {'listing' if len(rows) == 1 else 'listings'};", sum(1 for r in rows if r["deadline"]),
          "with a known deadline")
    print(time_line())


def time_line():
    """The local time for the scan reply. The scan takes its start and end time from the scripts, not from 'date'."""
    return f"Time now: {datetime.now():%Y-%m-%d %H:%M}."


if __name__ == "__main__":
    # validate.py and report.py import "build". Use this module for that, not a second copy with its own state.
    sys.modules.setdefault("build", sys.modules[__name__])
    main(sys.argv[1:])
