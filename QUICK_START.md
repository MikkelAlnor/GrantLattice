# GrantLattice

GrantLattice lists grants for PhD research stays abroad, conferences, courses and PhD projects. The default focus is biochemistry, molecular biology and natural sciences at SDU. It also includes grants open to all fields. GrantLattice starts with no listings; the first scan collects them for your profile. The dashboard runs locally; your search profile and reports stay on your computer unless you share them.

- `START_HERE.html`: Short guide. Open it in your browser.
- `dashboard.html`: Interactive dashboard with light/dark mode, deadlines, a timeline, a network graph, filters and search. Group the network by foundation, category or destination.
- **Listing updates:** `NEW` and `CHANGED DEADLINE` badges show what the latest scan changed. Use **New/changed only** to see only these.
- **Your shortlist:** Click ☆ on a listing to mark it Interested, or open a listing and mark it Interested, Applied or Skip. The marks are saved in your browser.
- **Exports:** Export the filtered list to CSV, or to a calendar file (`.ics`) with a reminder 7 days before each deadline.
- `grants.csv`: The same data for Excel.
- `settings.local.md`: Your private search profile (research fields, planned stay, destinations, grant types, search scope and notifications). Git ignores it. `settings.md` has the shared defaults. Tell OpenCode what to change.
- `WEEKLY_SCAN.md` and `SETUP.md`: Instructions for OpenCode. The weekly scan runs on Monday at 07:00.
- `data/*.json`: Your listings, one file per foundation group. The first scan creates them. Git ignores them. Run `python3 validate.py` to check the data, `check_links.py` to check the links, `build.py` to build the dashboard and `report.py` to write the weekly report.

## Requirements

Use Python 3. Run `python3 --version` first; current macOS versions do not always include Python. If it is missing, install Python from [python.org](https://www.python.org/downloads/). No Python packages are required.
