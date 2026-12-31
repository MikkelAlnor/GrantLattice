# Changelog

All notable changes to GrantLattice are in this file. The newest version is first. The version number is in the `VERSION` file.

## [Unreleased]

### Changes
- **Buy me a coffee.** The dashboard bar has a ☕ *Support* pill. It opens a QR code, a link to buymeacoffee.com/mikkelalnor and an email address for a supporter emblem. `START_HERE.html` shows the QR code and the link at the top, and the README has a badge. The dashboard still works offline: the QR code is in the page.

## [1.3.0] - 2026-12-31

The research agents read the official pages again with OpenCode 2.7 or later, the scan retries after a start without internet, and destination regions come from country codes.

### Features
- **Retry after a scan without internet.** If the computer sleeps at the scan time, OpenCode can start the scan during a short wake without internet. The scan then stops at once with "API Error: Can't reach the API server". A new automation, *Retry weekly scan – GrantLattice*, runs `retry_scan.py` every 30 minutes from 08:00 to 21:30. After such a failure, it starts the weekly scan again when the computer is online, at most 2 times a week. It uses no AI model. Setup creates it. For an existing installation, write "Repair the weekly scan." (an update with git does this).

### Fixes
- **The research agents read the official pages again with OpenCode 2.7 or later.** OpenCode 2.7 removed the `webfetch` tool. Agents now read pages with `fetch()` in Code Mode (the `execute` tool), and `opencode.json` did not let the research agents use Code Mode. So the scans used only search results, and the agents marked many listings as not checked. Now `opencode.json` allows Code Mode for the research agents. The other tools in Code Mode stay blocked, and so do calls to OpenCode's own API. With OpenCode 2.6 and earlier, the agents keep using the `webfetch` tool.
- **Correct destination regions.** The research agents now write the countries of each listing in a new field, `countries`, such as `["US"]`, `["europe", "IL"]` or `["worldwide"]`. The dashboard region comes from these countries, not from the destination text. Before, words in the text could give a wrong region. For example, "Latin America" gave USA/Canada, "World Congress in Singapore" gave Worldwide, and "Riga, Latvia" gave no region.
- **The Destinations setting knows every country.** Before, a country without its own region, such as Ireland, turned the destination filter off. Now the filter compares countries. For example, `Germany` shows the listings for Germany and for all of Europe, but not a listing only for Austria. Listings from an older scan keep the region rule until the next scan adds their countries.

### Changes
- New regions: Latin America, Africa and Antarctica.
- `validate.py` checks the `countries` field. It warns about listings without the field. The next scan adds it.
- `validate.py` warns about a place in the Destinations setting that the scripts do not know.
- Each scan checks the command of the retry automation at the start (step 1).
- The research instructions explain how to read a page with `fetch()`, and forbid sending data with it. If an agent cannot open web pages, the scan reply says so at the start, and `START_HERE.html` explains what to do.
- `SETUP.md` and `START_HERE.html` explain that the computer must be online at the scan time. Before, they said only that a missed scan runs when OpenCode next starts.

## [1.2.0] - 2026-12-29

New dashboard views, and a weekly scan that works with other AI providers. This release skips the numbers 1.1.0 and 1.1.1, because withdrawn test versions used them.

### Features
- **World map.** *By destination* in *Groups and overview* shows a world map. Each destination has a marker with its flag and the number of listings. Click a marker to open the destination.
- **Destination filter.** Show the listings of one destination: select it in *Filters*, click *Show these in the list* in an open destination, or click a destination in *At a glance*. The filter shows as a chip and is kept in the page address.
- **12-month deadline grid.** A grid of grant types and months replaces the deadline dots. Select a count to see the dates, funders and maximum awards. Then select a grant to open its details. The grid and its totals follow your filters.
- **Weekly scan with other AI providers.** The scan selects a small and a mid-size model from the provider of your session, for example Claude Haiku and Sonnet, or Gemini Flash and Pro. Before, it always selected Claude Haiku and Sonnet. The reply after the scan names the models.

### Changes
- *Deadlines in the next 12 months* folds open and closed, like *Groups and overview*. It starts closed.
- The upcoming cards show the category on a colour band. The list shows solid category tags. The 12-month grid writes each grant type in its category colour.
- The dashboard opens in light mode. Use the theme button for dark mode. `START_HERE.html` always shows in light mode.
- The weekly scan does steps 6–9 in one go after the research agents. If a scan stops, the reply says at which step and how to continue. The agent that repairs broken links uses the small model.
- Setup ends with "Setup is done". `START_HERE.html` explains how to see if the scan is running.
- **Install and update follow `main`.** The install guide clones `main` instead of a release tag. *"Update GrantLattice."* updates to the newest commit on `main`, also in a clone of a release tag.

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
