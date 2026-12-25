"""Validate the grant records in data/*.json.

The schema in this file mirrors the schema documented in WEEKLY_SCAN.md.
Validation is deliberately independent of build.py so it can run before a
dashboard build and in CI.
"""

from __future__ import annotations

import argparse
from datetime import date
import json
import math
from pathlib import Path
import subprocess
import sys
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
        row.get("foundation", "").strip().casefold(),
        row.get("program", "").strip().casefold(),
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
        unknown = sorted(set(row) - set(REQUIRED_FIELDS))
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


def _git_previous_sizes(
    root: Path, against_parent: bool = False
) -> tuple[dict[str, int] | None, list[str]]:
    """Read group sizes from Git to compare with the current data.

    Uncommitted changes to data/ (a local scan) are compared with HEAD.
    With against_parent (used in CI), a clean tree compares HEAD with HEAD^.
    Otherwise a clean tree has no local changes, so there is nothing to check.
    """

    root = root.resolve()
    skipped = ["Shrink check skipped: no previous commit to compare with (shallow clone?)"]
    try:
        top = Path(subprocess.check_output(
            ["git", "-C", str(root), "rev-parse", "--show-toplevel"],
            text=True, encoding="utf-8", stderr=subprocess.DEVNULL,
        ).strip())
    except (OSError, ValueError, subprocess.CalledProcessError):
        # Not a Git repository (for example a ZIP download).
        return None, skipped if against_parent else []
    try:
        dirty = subprocess.run(
            ["git", "-C", str(top), "diff", "--quiet", "HEAD", "--", "data"],
            stderr=subprocess.DEVNULL,
        ).returncode != 0
        if not dirty and not against_parent:
            return None, []
        base = "HEAD" if dirty else "HEAD^"
        subprocess.check_call(
            ["git", "-C", str(top), "rev-parse", "--verify", base],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        data_path = (root / "data").relative_to(top).as_posix()
        names = subprocess.check_output(
            ["git", "-C", str(top), "ls-tree", "-r", "--name-only", base, "--", data_path],
            text=True, encoding="utf-8", stderr=subprocess.DEVNULL,
        ).splitlines()
    except (OSError, ValueError, subprocess.CalledProcessError):
        return None, skipped

    current_names = {path.name for path in (root / "data").glob("*.json")}
    previous_sizes = {}
    warnings = []
    for relative in names:
        name = Path(relative).name
        if not name.endswith(".json"):
            continue
        try:
            raw = subprocess.check_output(
                ["git", "-C", str(top), "show", f"{base}:{relative}"],
                text=True, encoding="utf-8", stderr=subprocess.DEVNULL,
            )
            records = json.loads(raw)
        except (OSError, ValueError, subprocess.CalledProcessError, json.JSONDecodeError):
            continue
        if isinstance(records, list):
            previous_sizes[name] = len(records)
            if name not in current_names:
                warnings.append(f"data/{name}: group file was deleted (had {len(records)} listings)")
                previous_sizes.pop(name)
    return previous_sizes, warnings


def validate(
    root: Path = ROOT, previous_root: Path | None = None, against_parent: bool = False
) -> tuple[list[str], list[str]]:
    """Return (errors, warnings) for the repository's grant data."""

    data_dir = root / "data"
    if not data_dir.is_dir():
        return ["data/: directory does not exist"], []

    paths = sorted(data_dir.glob("*.json"))
    if not paths:
        return ["data/: no JSON files found"], []

    errors: list[str] = []
    seen: dict[tuple[str, str], tuple[str, int]] = {}
    for path in paths:
        errors.extend(validate_file(path, seen))

    warnings = []
    if previous_root is not None:
        previous = group_sizes(previous_root)
    else:
        previous, git_warnings = _git_previous_sizes(root, against_parent)
        warnings.extend(git_warnings)
    if previous is not None:
        warnings.extend(
            suspicious_group_size_changes(group_sizes(root), previous)
        )
    return errors, warnings


def main(argv: Iterable[str] | None = None) -> int:
    from build import configure_stdout
    configure_stdout()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--previous-dir",
        type=Path,
        help="optional repository directory to compare group sizes with",
    )
    parser.add_argument(
        "--against-parent",
        action="store_true",
        help="if data/ has no local changes, compare the last commit with its parent (used in CI)",
    )
    args = parser.parse_args(argv)

    errors, warnings = validate(ROOT, args.previous_dir, args.against_parent)
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    for error in errors:
        print(f"ERROR: {error}", file=sys.stderr)
    if errors:
        print(f"Validation failed with {len(errors)} error(s).", file=sys.stderr)
        return 1
    print(f"Validated {sum(group_sizes(ROOT).values())} grant records.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
