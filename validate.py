"""Validate the grant records in data/*.json and check the settings file.

The schema in this file mirrors the schema documented in WEEKLY_SCAN.md.
Data validation is deliberately independent of build.py so it can run before a
dashboard build. The settings check uses the settings parsers in build.py, so
the check and the scripts read the settings in the same way.
"""

from __future__ import annotations

import sys
if sys.version_info < (3, 9):
    print("GrantLattice needs Python 3.9 or newer. You have %d.%d. "
          "Install Python from https://www.python.org/downloads/" % sys.version_info[:2])
    sys.exit(1)

import argparse
from datetime import date
import json
import math
from pathlib import Path
import shutil
from typing import Iterable
from urllib.parse import urlsplit

import countries

ROOT = Path(__file__).resolve().parent

REQUIRED_FIELDS = (
    "foundation",
    "program",
    "category",
    "deadline",
    "deadline_note",
    "amount_text",
    "amount_max_dkk",
    "duration",
    "destination",
    "eligibility",
    "research_field",
    "description",
    "link",
    "source_verified",
)
# Optional deadline schedule fields, the date of the last check on the official website and the
# countries of the destination (countries.py). Records without them stay valid.
OPTIONAL_FIELDS = ("deadline_type", "recurrence", "lead_time_days", "last_checked", "countries")
DEADLINE_TYPES = ("fixed", "recurring", "rolling", "per-event")
TEXT_FIELDS = (
    "foundation",
    "program",
    "category",
    "deadline_note",
    "amount_text",
    "duration",
    "destination",
    "eligibility",
    "research_field",
    "description",
    "link",
)
# Maximum length in characters. Other text fields: TEXT_MAX.
FIELD_MAX = {"foundation": 300, "program": 300, "link": 2000}
TEXT_MAX = 5000
# Fields that may have line breaks and tabs. All other text must be one line.
MULTILINE_FIELDS = ("deadline_note", "eligibility", "description")
CONTROL_CHARS = __import__("re").compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
LINE_BREAKS = __import__("re").compile(r"[\t\n\r]")
ALLOWED_CATEGORIES = {
    "Research stay abroad",
    "Conference/travel",
    "Course/summer school",
    "PhD scholarship",
    "Project costs",
    "Other",
}


def _load_json(path: Path):
    """Load standard JSON and reject non-standard constants such as NaN.

    build.read_user_text() reads the file: a UTF-8 BOM is allowed, other encodings give a warning.
    """
    from build import read_user_text

    def reject_constant(value):
        raise ValueError(f"invalid JSON constant {value!r}")

    return json.loads(
        read_user_text(path),
        parse_constant=reject_constant,
    )


def _key(row: dict) -> tuple[str, str]:
    """Return the duplicate-detection key used by build.py, case-insensitively."""

    return (
        (row.get("foundation") if isinstance(row.get("foundation"), str) else "").strip().casefold(),
        (row.get("program") if isinstance(row.get("program"), str) else "").strip().casefold(),
    )


def _valid_date(value) -> bool:
    if not isinstance(value, str) or not __import__("re").fullmatch(
        r"\d{4}-\d{2}-\d{2}", value
    ):
        return False
    try:
        date.fromisoformat(value)
    except ValueError:
        return False
    return True


def valid_month_day(value) -> bool:
    """True for a real 'MM-DD'. '02-29' is allowed; build.py uses 28 Feb in non-leap years."""
    if not isinstance(value, str) or not __import__("re").fullmatch(r"\d{2}-\d{2}", value):
        return False
    try:
        date.fromisoformat("2024-" + value)
    except ValueError:
        return False
    return True


def _schedule_errors(row: dict, location: str) -> list[str]:
    """Check the optional deadline_type, recurrence and lead_time_days fields."""

    errors = []
    kind = row.get("deadline_type")
    if "deadline_type" in row and kind not in DEADLINE_TYPES:
        errors.append(f"{location}.deadline_type: must be one of {', '.join(DEADLINE_TYPES)}")
    if "recurrence" in row:
        dates = row["recurrence"]
        if not isinstance(dates, list) or not dates or not all(valid_month_day(d) for d in dates):
            errors.append(f"{location}.recurrence: must be a non-empty list of real MM-DD strings")
    elif kind == "recurring":
        errors.append(f"{location}.recurrence: required when deadline_type is recurring")
    if "lead_time_days" in row:
        days = row["lead_time_days"]
        if isinstance(days, bool) or not isinstance(days, int) or days <= 0:
            errors.append(f"{location}.lead_time_days: must be a positive whole number")
    return errors


def _text_errors(field: str, value, location: str) -> list[str]:
    """Check one string value: it must be valid UTF-8 text without control characters, and not too long."""

    errors = []
    values = value if isinstance(value, list) else [value]
    for item in values:
        if not isinstance(item, str):
            continue
        try:
            item.encode("utf-8")
        except UnicodeEncodeError:
            errors.append(f"{location}.{field}: has text that is not valid Unicode "
                          "(for example a lone \\ud800 escape). Remove or replace those characters")
            continue
        if CONTROL_CHARS.search(item):
            errors.append(f"{location}.{field}: has control characters. Remove them")
        elif field not in MULTILINE_FIELDS and LINE_BREAKS.search(item):
            errors.append(f"{location}.{field}: must be one line (no line breaks or tabs)")
        limit = FIELD_MAX.get(field, TEXT_MAX)
        if len(item) > limit:
            errors.append(f"{location}.{field}: is {len(item)} characters long; the maximum is {limit}")
    return errors


def _valid_https_url(value) -> bool:
    if not isinstance(value, str) or not value or len(value) > FIELD_MAX["link"] \
            or any(char.isspace() for char in value) or CONTROL_CHARS.search(value):
        return False
    try:
        parsed = urlsplit(value)
        # Accessing port also makes malformed ports fail validation.
        parsed.port
    except ValueError:
        return False
    return parsed.scheme == "https" and bool(parsed.hostname)


def validate_file(path: Path, seen: dict[tuple[str, str], tuple[str, int]]) -> list[str]:
    """Validate one data file and add its keys to *seen*."""

    errors: list[str] = []
    try:
        data = _load_json(path)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"{path.name}: cannot read JSON ({exc})"]

    if not isinstance(data, list):
        return [f"{path.name}: top level must be a JSON array"]

    for index, row in enumerate(data):
        location = f"{path.name}[{index}]"
        if not isinstance(row, dict):
            errors.append(f"{location}: record must be a JSON object")
            continue

        missing = [field for field in REQUIRED_FIELDS if field not in row]
        unknown = sorted(set(row) - set(REQUIRED_FIELDS) - set(OPTIONAL_FIELDS))
        if missing:
            errors.append(f"{location}: missing field(s): {', '.join(missing)}")
        if unknown:
            errors.append(f"{location}: unknown field(s): {', '.join(unknown)}")

        for field in TEXT_FIELDS:
            if field in row and (
                not isinstance(row[field], str) or not row[field].strip()
            ):
                errors.append(f"{location}.{field}: must be a non-empty string")

        # Every string value, also in unknown fields: a lone surrogate would make the build fail mid-write.
        for field, value in row.items():
            errors.extend(_text_errors(str(field), value, location))

        if "category" in row and row["category"] not in ALLOWED_CATEGORIES:
            errors.append(
                f"{location}.category: {row['category']!r} must be one of "
                + ", ".join(sorted(ALLOWED_CATEGORIES))
            )

        if "deadline" in row and row["deadline"] is not None and not _valid_date(
            row["deadline"]
        ):
            errors.append(f"{location}.deadline: must be an ISO date (YYYY-MM-DD) or null")

        errors.extend(_schedule_errors(row, location))

        if "countries" in row:
            errors.extend(f"{location}.countries: {problem}" for problem in countries.problems(row["countries"]))

        checked = row.get("last_checked")
        if checked is not None and not _valid_date(checked):
            errors.append(f"{location}.last_checked: must be an ISO date (YYYY-MM-DD)")
        elif checked is not None and checked > date.today().isoformat():
            errors.append(f"{location}.last_checked: {checked} is in the future")

        amount = row.get("amount_max_dkk")
        if amount is not None and (
            isinstance(amount, bool)
            or not isinstance(amount, (int, float))
            or not math.isfinite(amount)
        ):
            errors.append(
                f"{location}.amount_max_dkk: must be a finite number or null"
            )

        if "link" in row and not _valid_https_url(row["link"]):
            errors.append(f"{location}.link: must be an HTTPS URL")

        if "source_verified" in row and not isinstance(row["source_verified"], bool):
            errors.append(f"{location}.source_verified: must be true or false")

        if "foundation" in row and "program" in row:
            key = _key(row)
            if key in seen:
                previous_file, previous_index = seen[key]
                errors.append(
                    f"{location}: duplicate foundation+program key; "
                    f"already present at {previous_file}[{previous_index}]"
                )
            else:
                seen[key] = (path.name, index)

    return errors


def missing_countries(data_root: Path) -> list[str]:
    """Return one warning for the listings without a countries field, with the number in each file.

    The field is optional, so data from an older scan stays valid. build.py then finds the countries in
    the destination text. The next scan adds the field.
    """

    counts = {}
    data_dir = data_root / "data"
    for path in sorted(data_dir.glob("*.json")) if data_dir.is_dir() else []:
        try:
            records = _load_json(path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        number = sum(isinstance(r, dict) and "countries" not in r for r in records) if isinstance(records, list) else 0
        if number:
            counts[path.name] = number
    if not counts:
        return []
    total = sum(counts.values())
    files = ", ".join(f"data/{name} ({number})" for name, number in counts.items())
    what, their = ("1 listing has", "its") if total == 1 else (f"{total} listings have", "their")
    return [f"{what} no countries field: {files}. build.py finds {their} countries in the destination text. "
            "The next scan adds the field."]


def group_sizes(data_root: Path) -> dict[str, int]:
    """Return record counts for valid, array-shaped data files."""

    counts = {}
    data_dir = data_root / "data"
    for path in sorted(data_dir.glob("*.json")):
        try:
            records = _load_json(path)
        except (OSError, ValueError, json.JSONDecodeError):
            continue
        if isinstance(records, list):
            counts[path.name] = len(records)
    return counts


def suspicious_group_size_changes(
    current: dict[str, int],
    previous: dict[str, int],
    *,
    minimum_change: int = 3,
    minimum_new_group: int = 3,
    relative_change: float = 0.4,
) -> list[str]:
    """Report groups that shrank a lot (at least 40% and at least 3 listings).

    Growth is not reported: new listings cannot cause data loss.
    """

    warnings = []
    for name in sorted(set(current) | set(previous)):
        old = previous.get(name, 0)
        new = current.get(name, 0)
        if new >= old:
            continue
        if new == 0:
            if old >= minimum_new_group:
                warnings.append(f"{name}: group shrank from {old} to {new}")
            continue
        if old - new >= minimum_change and (old - new) / old >= relative_change:
            warnings.append(f"{name}: group shrank from {old} to {new}")
    return warnings


# Files that the user can create in the project folder on purpose. The file check ignores them.
# .gitignore has the same names, so Git does not show them either.
CHECK_FILES_IGNORE = ("grantlattice-marks*.json",)
# New files and folders that OpenCode reads as instructions or settings. The file check stops the scan
# for them, and the STOP message says what they are (agent_file_note()).
AGENT_FILES = ("AGENTS.md", "CLAUDE.md", "opencode.json", "opencode.jsonc", ".opencode", ".claude", ".agents")
# check_files() status when Git refuses to work in the folder. main() prints a WARNING and exits with this code.
GIT_REFUSED_EXIT = 3


def _git(args: list[str], root: Path):
    """Run git in root. Return (proc, None), or (None, reason) if git cannot run."""
    import subprocess
    try:
        return subprocess.run(["git", *args], cwd=str(root), stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, timeout=60), None
    except (OSError, subprocess.SubprocessError) as exc:
        return None, f"Git is not available ({type(exc).__name__})"


def _git_failure(proc, root: Path) -> tuple[str, list[str]]:
    """Return the check_files() result for a git command that failed: read Git's error message."""
    import re
    err = proc.stderr.decode("utf-8", "replace")
    if "dubious ownership" in err.lower():
        # Use the folder in Git's own form, if possible from the command that Git suggests: on Windows
        # C:/Users/..., and for a network share %(prefix)///server/share/... Git puts unusual paths in '...'.
        suggested = re.search(r"safe\.directory[ \t]+(\S[^\r\n]*)", err)
        where = re.search(r"repository at '([^'\r\n]+)'", err)
        if suggested:
            path = suggested.group(1).strip()
            if len(path) > 1 and path[0] == path[-1] == "'":
                path = path[1:-1].replace("'\\''", "'")
        else:
            path = where.group(1) if where else root.resolve().as_posix()
        return "refused", [
            "Git refuses to check this folder (\"dubious ownership\"): the folder belongs to another user account. "
            "This is common on another drive, a USB disk or a network share.",
            "The file check did not run. Do not continue the scan. Show this warning to the user.",
            "If the user trusts this folder, they can run this command once and then start the scan again:",
            f'  git config --global --add safe.directory "{path}"',
        ]
    if "not a git repository" in err.lower():
        return "skipped", ["this folder is not a Git clone"]
    first = next((line.strip() for line in err.splitlines() if line.strip()), f"exit code {proc.returncode}")
    return "skipped", [f"Git could not check the folder ({first[:200]})"]


def check_files(root: Path = ROOT) -> tuple[str, list[str]]:
    """Check that the tracked project files did not change, for the start of each scan.

    Return one of:
    - ("ok", []);
    - ("changed", [git status lines]): stop the scan;
    - ("refused", [message lines]): Git refuses the folder ("dubious ownership"). Ask the user;
    - ("skipped", [reason]): no Git, not a Git clone (a ZIP install), the folder is inside another
      Git repository, or another Git error.
    The scan runs this script instead of a git command, so the same allowed command works
    in every OpenCode setup, also when a plugin rewrites shell commands.
    """
    import fnmatch
    # --show-prefix prints the folder's path inside its Git repository: empty for the top folder of a clone.
    # A ZIP unpacked inside another repository gets a prefix such as "GrantLattice/". Git compares the
    # folders itself, so drive letters, letter case and links do not matter.
    proc, reason = _git(["rev-parse", "--show-prefix"], root)
    if proc is None:
        return "skipped", [reason]
    if proc.returncode != 0:
        return _git_failure(proc, root)
    if proc.stdout.decode("utf-8", "replace").strip():
        return "skipped", ["the folder is inside another Git repository"]
    proc, reason = _git(["status", "--porcelain", "--untracked-files=normal"], root)
    if proc is None:
        return "skipped", [reason]
    if proc.returncode != 0:
        return _git_failure(proc, root)
    changed = []
    for line in proc.stdout.decode("utf-8", "replace").splitlines():
        path = line[3:].strip().strip('"')
        name = path.rsplit("/", 1)[-1]
        if line.strip() and not any(fnmatch.fnmatch(name, pat) for pat in CHECK_FILES_IGNORE):
            changed.append(line)
    return ("changed", changed) if changed else ("ok", [])


def agent_file_note(line: str) -> str | None:
    """Return a note for a new file or folder (a '?? name' git status line) that OpenCode reads, else None."""
    if not line.startswith("??"):
        return None
    name = line[3:].strip().strip('"')
    if name.rstrip("/").rsplit("/", 1)[-1] not in AGENT_FILES:
        return None
    what = "folder" if name.endswith("/") else "file"
    return (f"This new {what} has instructions or settings for OpenCode. If the user did not make it, "
            f"they should delete it. To keep it, add the line {name} to the file .git/info/exclude.")


def backup(root: Path = ROOT) -> int:
    """Copy data/*.json to state/previous/data/ and return the number of listings saved.

    The weekly scan runs this before the research agents start, so validate()
    can compare the new data with the data from before the scan.
    """

    source = root / "data"
    target = root / "state" / "previous" / "data"
    target.mkdir(parents=True, exist_ok=True)
    for old in target.glob("*.json"):
        old.unlink()
    from build import atomic_write

    for path in sorted(source.glob("*.json")) if source.is_dir() else []:
        atomic_write(target / path.name, path.read_bytes())
        shutil.copystat(path, target / path.name)
    return sum(group_sizes(root / "state" / "previous").values())


def validate(
    root: Path = ROOT, previous_root: Path | None = None
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the repository's grant data."""

    data_dir = root / "data"
    # A new installation has no listings until the first scan. This is valid.
    paths = sorted(data_dir.glob("*.json")) if data_dir.is_dir() else []

    errors: list[str] = []
    seen: dict[tuple[str, str], tuple[str, int]] = {}
    for path in paths:
        errors.extend(validate_file(path, seen))

    warnings = []
    if previous_root is None and (root / "state" / "previous" / "data").is_dir():
        previous_root = root / "state" / "previous"
    if previous_root is not None:
        current, previous = group_sizes(root), group_sizes(previous_root)
        for name in sorted(set(previous) - set(current)):
            warnings.append(f"data/{name}: group file was deleted (had {previous[name]} listings)")
        warnings.extend(suspicious_group_size_changes(
            current, {k: v for k, v in previous.items() if k in current}))
    warnings.extend(missing_countries(root))
    return errors, warnings


# ---------------------------------------------------------------- settings check
# Settings that the scripts or the scan instructions read. profile_filters() in
# build.py finds the PREFIX_KEYS by their start, so longer names work for them too.
SETTING_KEYS = (
    "Research fields", "University / faculty", "PhD status", "Planned stay", "Goal",
    "Grant types", "Destinations", "Stay duration", "Internal university funds",
    "Grants that require membership (for example, in a society)", "Minimum amount",
    "Search scope", "Foundation list", "Scan day", "Scan time", "Time zone", "Notice (days)",
)
PREFIX_KEYS = ("Destinations", "Internal", "Grants that require membership", "Minimum amount")
YES_NO_KEYS = ("Internal", "Grants that require membership")
SETTING_SECTIONS = ("profile", "what to include", "foundation groups", "schedule", "notifications")
SEARCH_SCOPES = ("narrow", "normal", "broad")
# The group names are fixed. Each group has one file in data/ (settings.md, "Foundation groups").
GROUPS = ("dk_major", "dk_grants", "sdu", "phd_project", "bilateral", "eu", "international", "discovered")
FIX = "Tell OpenCode the fix, or edit the line."


def _closest(word: str, choices: Iterable[str]) -> str | None:
    """Return the choice that is most similar to *word* (case-insensitive), or None."""

    import difflib

    lower = {choice.lower(): choice for choice in choices}
    match = difflib.get_close_matches(word.lower(), list(lower), n=1, cutoff=0.6)
    return lower[match[0]] if match else None


def _hint(word: str, choices: Iterable[str]) -> str:
    best = _closest(word, choices)
    return f" Did you mean '{best}'?" if best else ""


def _known_key(key: str) -> str | None:
    """Return the name that the scripts use for *key*, or None if they ignore it."""

    if key in SETTING_KEYS:
        return key
    return next((p for p in PREFIX_KEYS if key.lower().startswith(p.lower())), None)


def _value_problem(key: str, value: str, name: str = "") -> str | list[str] | None:
    """Check one setting value with the parsers in build.py.

    *key* is the name that the scripts use. *name* is the name in the file.
    Return None, one message, or a list of messages (one per unknown grant type or place).
    """

    import re
    import build

    if key == "Search scope":
        word = (re.match(r"\w*", value).group() or value).lower()
        if word not in SEARCH_SCOPES:
            return (f"Search scope is '{value}'. Use narrow, normal or broad."
                    + _hint(word, SEARCH_SCOPES))
    elif key == "Minimum amount":
        if re.search(r"\bnone\b|\bno\b", value, re.I):
            return None
        amount = build.min_amount(value)
        if amount and (re.search(r"\b(?:EUR|USD|GBP|CHF|JPY|SEK|NOK)\b|[€$£]", value, re.I)
                       or re.search(r"\d\s*(?:k|m|mio|million|thousand)\b", value, re.I)):
            return (f"The scripts read the minimum amount '{value}' as DKK {amount:,.0f}. "
                    "Write the full amount in DKK, for example 'DKK 10,000'.")
        number = re.search(r"\d[\d.,\s]*", value)
        if amount is None and (not number or re.search(r"[1-9]", number.group())):
            return (f"The scripts cannot read the minimum amount '{value}', so they use no minimum. "
                    "Use 'none' or a value such as 'DKK 10,000'.")
    elif key == "Notice (days)":
        days = re.fullmatch(r"\s*(\d+)\s*(?:days?)?\s*", value, re.I)
        if not days or not 1 <= int(days.group(1)) <= 365:
            used = build.notice_days({"Notice (days)": value})
            return (f"Notice (days) is '{value}'. Use a whole number from 1 to 365. "
                    f"The scripts now use {used}.")
    elif key == "Grant types":
        parts = [p.strip() for p in value.split(",") if p.strip()]
        if [p.lower() for p in parts] == ["all"]:
            return None
        unknown = [p for p in parts if not any(c.lower() in p.lower() for c in build.CATS)]
        if unknown:
            rest = ("The scripts now show all grant types." if len(unknown) == len(parts)
                    else "The scripts ignore it.")
            return [f"'{p}' is not a grant type. {rest}"
                    + (_hint(p, build.CATS) or " Use one of: " + ", ".join(build.CATS) + ".")
                    for p in unknown]
    elif key == "Destinations":
        places = [p.strip() for p in re.split(r",|;|\band\b|/", value) if p.strip()]
        specific = [p for p in places if build.region(p) not in ("Worldwide", "Unspecified")
                    and not build.ALL_PLACES.search(p)]
        known = build.profile_filters({"Destinations": value})["places"]
        if specific and not known:
            return (f"Destinations has 'worldwide' (or all, any, anywhere) together with {', '.join(specific)}. "
                    "The scripts then show grants for all destinations. "
                    "Use 'worldwide' alone, or list only the countries.")
        # "and" is not a separator here, so names such as "Bosnia and Herzegovina" stay whole.
        unknown = [p.strip() for p in re.split(r",|;|/", value)
                   if p.strip() and not build.ALL_PLACES.search(p) and not countries.parse(p)]
        rest = "so they ignore it" if known else "so they show grants for all destinations"
        return [f"Destinations has '{p}'. The scripts do not know this place, {rest}. "
                "Use country names, such as Germany, areas, such as Europe, or 'worldwide'." for p in unknown]
    elif key.lower().startswith(tuple(p.lower() for p in YES_NO_KEYS)):
        word = (re.match(r"\w*", value).group() or value).lower()
        if word not in ("yes", "no"):
            used = "no" if value.lower().startswith("n") else "yes"
            return f"'{name or key}' is '{value}'. Use yes or no. The scripts now read it as {used}."
    elif key == "Scan day":
        used = build.schedule({"Scan day": value})["day"]
        if value.strip().capitalize() != used:
            return f"Scan day is '{value}'. Use a day such as Monday. The scripts now use {used}."
    elif key == "Scan time":
        used = build.schedule({"Scan time": value})["time"]
        if value.strip() != used:
            return f"Scan time is '{value}'. Use HH:MM, for example 07:00. The scripts now use {used}."
    elif key == "Time zone":
        # build.schedule() uses the default for a name that is not valid, so the dashboard never shows it.
        known = build.known_time_zones()  # Empty without a time zone database (Windows without the tzdata package).
        if not build.valid_time_zone(value.strip()):
            return (f"Time zone '{value}' is not known. Use a name such as Europe/Copenhagen. "
                    f"The scripts now use {build.DEFAULT_TZ}." + (_hint(value.strip(), known) if known else ""))
    return None


def check_settings(root: Path | None = None) -> list[str]:
    """Return warnings for the active settings file (settings.local.md, else settings.md).

    The check looks for unknown setting names and for values that the scripts
    cannot use. All problems are warnings, not errors: build.py and report.py
    then use a safe default, so they still work.
    """

    import re
    import build

    path = build.settings_file(root)
    if not path.exists():
        return []
    try:
        lines = build.read_user_text(path).splitlines()
    except (OSError, UnicodeDecodeError) as exc:
        return [f"{path.name}: the file cannot be read ({exc}). Tell OpenCode to repair it."]

    warnings = []
    section = ""
    first_line: dict[str, int] = {}
    for number, line in enumerate(lines, 1):
        heading = re.match(r"#+\s*(.*)", line)
        if heading:
            section = heading.group(1).strip().lower()
            continue
        checked = section.startswith(SETTING_SECTIONS)
        where = f"{path.name} line {number}:"
        setting = build.SETTING_LINE.match(line)
        if setting:
            key, value = setting.group(1).strip(), setting.group(2).strip()
            # The lines that explain narrow, normal and broad are not settings.
            if key.lower() in SEARCH_SCOPES:
                continue
            known = _known_key(key)
            if known is None:
                if checked:
                    warnings.append(f"{where} The setting '{key}' is not known, so the scripts ignore it."
                                    + _hint(key, SETTING_KEYS) + " " + FIX)
                continue
            if key in first_line:
                warnings.append(f"{where} '{key}' is also on line {first_line[key]}. "
                                "The scripts use only the last line. Remove one of the lines.")
            first_line[key] = number
            problems = _value_problem(known, value, key) or []
            for problem in [problems] if isinstance(problems, str) else problems:
                warnings.append(f"{where} {problem} {FIX}")
        elif checked and line.startswith("- **"):
            group = re.match(r"- \*\*(\w+)\*\*(?:\s*\(.*\))?\s*:\s*(.*)$", line)
            if section.startswith("foundation groups") and group:
                if group.group(1) not in GROUPS:
                    warnings.append(f"{where} '{group.group(1)}' is not a foundation group. The group names are fixed: "
                                    + ", ".join(GROUPS) + "." + _hint(group.group(1), GROUPS) + f" {FIX}")
                if not build.GROUP_LINE.match(line):
                    warnings.append(f"{where} The group '{group.group(1)}' is set to '{group.group(2).strip()}'. "
                                    f"Use yes or no. The scripts now treat the group as on. {FIX}")
            else:
                name = re.match(r"- \*\*(.*?)\*\*", line)
                hint = _hint(name.group(1).strip(" :"), SETTING_KEYS) if name else ""
                warnings.append(f"{where} The scripts cannot read this line. "
                                f"Write it as '- **Name:** value'.{hint} {FIX}")
    return warnings


def main(argv: Iterable[str] | None = None) -> int:
    from build import configure_stdout, term_safe
    configure_stdout()
    # allow_abbrev=False: only the full option names work, so a typo such as --check is an error (exit code 2).
    parser = argparse.ArgumentParser(prog="validate.py", description=__doc__, allow_abbrev=False)
    parser.add_argument(
        "--previous-dir",
        type=Path,
        help="directory with an older data/ folder to compare group sizes with "
             "(default: state/previous, the backup made before the last scan)",
    )
    parser.add_argument(
        "--check-files",
        action="store_true",
        help="check that the GrantLattice files did not change since the last update (run this first in a scan). "
             f"Exit code 0: continue the scan; 1: STOP, files changed; {GIT_REFUSED_EXIT}: WARNING, "
             "Git refuses the folder, ask the user",
    )
    parser.add_argument(
        "--backup",
        action="store_true",
        help="save a copy of data/ in state/previous/ (run this before a scan)",
    )
    args = parser.parse_args(argv)

    if args.check_files:
        import build  # for time_line(); validate.py imports build only where it needs it
        status, lines = check_files(ROOT)
        if status == "skipped":
            print(term_safe(f"Skipped the file check: {lines[0]}. Continue the scan."))
            print(build.time_line())
            return 0
        if status == "ok":
            print("Project files unchanged. Continue the scan.")
            print(build.time_line())
            return 0
        if status == "refused":
            print(term_safe("WARNING: " + "\n".join(lines)), file=sys.stderr)
            return GIT_REFUSED_EXIT
        print("STOP: these project files changed since the last update:", file=sys.stderr)
        other_new = False
        for line in lines:
            print(term_safe("  " + line), file=sys.stderr)
            note = agent_file_note(line)
            if note:
                print(term_safe("    " + note), file=sys.stderr)
            other_new = other_new or (line.startswith("??") and not note)
        print("Do not continue the scan. Tell the user to check the changes with 'git diff' "
              "and to start the scan again when the changes are expected.", file=sys.stderr)
        if other_new:
            print("Lines with ?? are new files. To keep a new file that the user made on purpose, "
                  "add its name on its own line to the file .git/info/exclude.", file=sys.stderr)
        return 1
    if args.backup:
        print(f"Saved a backup of {backup(ROOT)} listings in state/previous/data/.")
        return 0
    errors, warnings = validate(ROOT, args.previous_dir)
    # Messages can quote text from the data files, so terminal control characters are removed.
    for warning in check_settings(ROOT):
        print(term_safe(f"SETTINGS WARNING: {warning}"), file=sys.stderr)
    for warning in warnings:
        print(term_safe(f"WARNING: {warning}"), file=sys.stderr)
    for error in errors:
        print(term_safe(f"ERROR: {error}"), file=sys.stderr)
    if errors:
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1
    total = sum(group_sizes(ROOT).values())
    if total:
        print(f"Validated {total} grant records.")
    else:
        print("No listings yet. Run the first scan to collect them.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
