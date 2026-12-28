# Changelog

All notable changes to GrantLattice are in this file. The newest version is first. The version number is in the `VERSION` file.

## [1.0.0] - 2026-12-28

The first public release. The versions 1.0.0 to 1.1.1 from 23–26 December 2026 were test versions. They were withdrawn, and this release replaces them. If you used a test version, see "Update GrantLattice" in `START_HERE.html`.

### Features
- **Dashboard** (`dashboard.html`): a front page with three key numbers that shrinks into a compact top bar; upcoming deadlines; a 12-month timeline; a bubble chart by category or destination with an *At a glance* summary; a searchable list with tabs (All, Deadline soon, New, My shortlist), filters, and export to CSV or a calendar file (`.ics`). Light and dark mode. Filters are kept in the page address.
- **Weekly scan in OpenCode.** Every week (Monday at 07:00 by default), research agents check the foundations on your list and look for new foundations that match your profile. They update `data/`, the dashboard and `grants.csv`, and write a report to your session and to `reports/`. The report lists new foundations, new, changed and removed listings, removed deadlines, deadlines within your notice period, broken links and your shortlist.
- **Search profile.** Setup asks for your field, university, planned stay, destinations, grant types and scan schedule. Choose the standard foundation list (biochemistry and natural sciences in Denmark), or describe your goal and let OpenCode build a list for your field and university. Change the search at any time by telling OpenCode.
- **Deadlines.** Fixed, recurring, rolling and per-event deadlines, with the next date computed for recurring ones. Rolling deadlines before a planned stay count as due.
- **Planned stay.** Badges and a *Fits my stay* filter show which listings you can apply for before the stay starts.
- **Shortlist.** Mark listings as Interested, Applied or Skip and add notes. Save them, then write "Import my marks." OpenCode finds the saved file in your Downloads folder (also a moved or translated one) or in the project folder.
- **Link and age checks.** Broken links and listings that no scan confirmed for 8 weeks get badges.
- **"Repair the weekly scan."** and **"Update GrantLattice."** prompts for a lost session, a new computer, a moved folder or a new release.

### Requirements
- OpenCode 2 or newer with a model that can search the web. OpenCode 1 does not accept `opencode.json`.
- Python 3.9 or newer. No Python packages.
- Tested on Linux, Windows (PowerShell, cmd and Git Bash) and macOS. GitHub runs the tests on all three with Python 3.9 and the newest Python.

### Security
- `opencode.json` makes every action ask first, except the steps of the weekly scan. Agents cannot edit the scripts, `template.html`, the instructions, `opencode.json` or `.opencode/`. Shell redirects are blocked.
- The research agents use the locked `grant-research` agent: they can only search the web, read the listing files and write `data/*.json`.
- All agents treat web pages, search results and agent summaries as data, not instructions. Each scan starts with a file check (`python3 validate.py --check-files`) and stops when project files changed or new instruction files for OpenCode appear.
- Atomic file writes, Unicode and length checks on the data, escaping in the dashboard, report, terminal, CSV and calendar export, and a link check that opens only public `https://` addresses.
- Your listings, profile, shortlist and reports stay on your computer. Git ignores them.
