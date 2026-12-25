"""Validate the grant records in data/*.json.

The schema in this file mirrors the schema documented in WEEKLY_SCAN.md.
Validation is deliberately independent of build.py so it can run before a
dashboard build.
"""

from __future__ import annotations

import sys
if sys.version_info < (3, 8):
    print("GrantLattice needs Python 3.8 or newer. You have %d.%d. "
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
# Optional deadline schedule fields. Records without them stay valid.
OPTIONAL_FIELDS = ("deadline_type", "recurrence", "lead_time_days")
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
ALLOWED_CATEGORIES = {
    "Research stay abroad",
    "Conference/travel",
    "Course/summer school",
    "PhD scholarship",
    "Project costs",
    "Other",
}


def _load_json(path: Path):
    """Load standard JSON and reject non-standard constants such as NaN."""

    def reject_constant(value):
        raise ValueError(f"invalid JSON constant {value!r}")

    return json.loads(
        path.read_text(encoding="utf-8"),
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


def _valid_https_url(value) -> bool:
    if not isinstance(value, str) or not value or any(char.isspace() for char in value):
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
    for path in sorted(source.glob("*.json")) if source.is_dir() else []:
        shutil.copy2(path, target / path.name)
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
    return errors, warnings


def main(argv: Iterable[str] | None = None) -> int:
    from build import configure_stdout
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--previous-dir",
        type=Path,
        help="directory with an older data/ folder to compare group sizes with "
             "(default: state/previous, the backup made before the last scan)",
    )
    parser.add_argument(
        "--backup",
        action="store_true",
        help="save a copy of data/ in state/previous/ (run this before a scan)",
    )
    args = parser.parse_args(argv)

    if args.backup:
        print(f"Saved a backup of {backup(ROOT)} listings in state/previous/data/.")
        return 0
    errors, warnings = validate(ROOT, args.previous_dir)
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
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
