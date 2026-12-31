# File overview

This page explains what each file and folder in GrantLattice is. For the user guide, open `START_HERE.html`.

## What you open

| File | Purpose |
|---|---|
| `START_HERE.html` | Step-by-step guide. Open it in your browser. |
| `dashboard.html` | The dashboard. `build.py` generates it. |
| `grants.csv` | The same listings for Excel. `build.py` generates it. The file uses `;` as the separator. Excel with Danish or other European settings opens it directly. With English settings, use **Data → From Text/CSV** in Excel and choose **Semicolon**. |
| `reports/` | One weekly report for each scan, for example `2026-12-23.md`. Git ignores this folder. |

## Your data

| File or folder | Purpose |
|---|---|
| `data/*.json` | Your listings, one file per foundation group. `data/discovered.json` holds the new foundations that the scan finds. The first scan creates the files. Git ignores them. |
| `settings.local.md` | Your private search profile. Git ignores it. |
| `settings.md` | The shared default search profile. The scripts use it only when `settings.local.md` is missing. It holds the standard foundation list and defines the search scope (narrow, normal, broad). |
| `state/` | Scan history. Git ignores this folder. See below. |

### The `state/` folder

| File or folder | Purpose |
|---|---|
| `added.json` | The date when each listing first appeared. The dashboard shows it as **Added**. Do not delete it. |
| `history/` | One snapshot of the listings for each scan day, for example `2026-12-23.json`. `report.py` compares the scan with the newest file from before today. Because of this, a second scan on the same day gives the same report. The folder keeps the 26 newest files. |
| `snapshot.json` | The listings at the last scan. `report.py` uses it only when `history/` has no older scan, for example after an update from an older version. |
| `last_scan.json` | The listings that are new or changed in the last scan. The dashboard uses it for the `NEW` and `CHANGED DEADLINE` badges. |
| `links.json` | The results of the last link check. `check_links.py` writes it. The dashboard shows the **Broken link** badge from it, and the report lists the broken links. |
| `previous/` | A backup of `data/` from before the last scan (`validate.py --backup` creates it). |
| `retry.json` | The failed scans that `retry_scan.py` started again, and the number of retries this week. |
| `marks.json` | Your shortlist marks and notes. Click **Save my marks** in the dashboard, then tell OpenCode "Import my marks." (`python3 build.py --import-marks`). The script finds the saved file in your Downloads folder or in the project folder, and adds the marks to this file. `python3 build.py --import-marks PATH` uses the file at `PATH`. `build.py` adds the marks to the dashboard. |
| `marks.backup.json` | A copy of `marks.json` from before the last import. |

## Instructions for OpenCode

| File | Purpose |
|---|---|
| `SETUP.md` | Setup instructions. You start them with "Read SETUP.md. Configure the weekly scan." |
| `WEEKLY_SCAN.md` | Instructions for the weekly scan, including the listing schema. |
| `opencode.json` | Permissions. Every action asks first, except the steps of the weekly scan. It defines the locked `grant-research` agent: the research agents can only search the web, read the listing files and write `data/*.json`. Scripts, instructions and settings files cannot be edited by agents. |

## Scripts and code

| File | Purpose |
|---|---|
| `build.py` | Builds `dashboard.html` and `grants.csv` from `data/`. |
| `report.py` | Compares `data/` with the last snapshot and writes the weekly report. |
| `validate.py` | Checks the data files and the settings. `--backup` saves a copy of `data/` before a scan. |
| `check_links.py` | Checks that the link of each listing still opens. |
| `retry_scan.py` | Starts the weekly scan again when it failed because the computer had no internet. The automation "Retry weekly scan – GrantLattice" runs it every 30 minutes. |
| `countries.py` | The country codes, country names and regions. `build.py` and `validate.py` use it to read the destinations. |
| `template.html` | The dashboard template that `build.py` uses. |
| `tests/` | Unit tests. |
| `.github/workflows/ci.yml` | GitHub runs the unit tests on every push. |
| `.github/dependabot.yml` | Dependabot checks each week for new versions of the GitHub Actions in `ci.yml`. |

## Other

| File or folder | Purpose |
|---|---|
| `docs/` | Images for the README: `logo.svg`, `preview.png`, `worldmap.png` and `quickstart.svg`. Also `bmc_qr.png`, the Buy Me a Coffee QR code that `template.html` and `START_HERE.html` embed. |
| `.gitattributes` | Keeps `.github/` out of the release ZIP (`git archive`). |
| `LICENSE` | The MIT License. |
| `SECURITY.md` | How to report a security problem, and how to verify a download. |
| `VERSION` | The version number. `CHANGELOG.md` lists the changes in each version. |

## Release checklist

For maintainers. Do these steps for each release. Replace `vX.Y.Z` with the new version.

1. Run `python3 -m unittest discover -s tests`. All tests must pass. The CI run on GitHub must be green.
2. Write the new version in `VERSION`. Add the changes to `CHANGELOG.md`. Commit the changed files.
3. Make an annotated tag: `git tag -a vX.Y.Z -m "vX.Y.Z"`.
4. Build the ZIP from the tag: `git archive --format=zip --prefix=GrantLattice/ -o GrantLattice.zip vX.Y.Z`.
5. Unpack the ZIP in a new, empty folder. Run the tests there. Also clone the tag into a new, empty folder and run `python3 validate.py --check-files` there. It must print "Project files unchanged". Your own clone can hide problems, because `.git/info/exclude` can ignore files that a new user does not ignore.
6. Calculate the checksum: `shasum -a 256 GrantLattice.zip` (on Linux: `sha256sum GrantLattice.zip`).
7. Push the tag. Publish the release with `GrantLattice.zip`. Write the SHA-256 checksum in the release note.
