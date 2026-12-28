# Changelog

All notable changes to GrantLattice are in this file. The newest version is first. The version number is in the `VERSION` file.

## [Unreleased]

Fixes from a test on Linux, Windows and macOS from the view of a new user.

### Changed
- **Python 3.9 or newer.** Python 3.8 is no longer supported (it reached its end of life in 2024). CI now runs the tests on Linux, Windows and macOS with Python 3.9 and the newest Python.
- **The docs say that GrantLattice needs OpenCode 2 or newer.** OpenCode 1 does not accept `opencode.json`. The guide shows the error message and what to do.
- **Install.** The clone command gets the latest release (`git clone --branch vX.Y.Z …`) and no longer uses `~`, which Windows does not understand. The guide tells Windows users how to avoid a second `GrantLattice` folder inside the first after **Extract All**, and setup stops if `SETUP.md` is not in the opened folder. The guide recommends the home folder, not a folder that OneDrive or iCloud syncs, and has one extract line per system, plus `sha256sum` for Linux.
- **Setup creates `settings.local.md` with the read and write tools,** so no shell command is needed on Windows. The update steps also give the PowerShell commands. After a ZIP update, the user opens the new folder and writes "Repair the weekly scan." If `automation.update` is missing (OpenCode before 2.6), setup deletes and creates the automation again after it asks.
- The research agents get the path of their file relative to the project folder (for example `data/eu.json`), not an absolute path.
- `opencode.json` states that the scan can list automations and models without a question. Changes to automations still ask.
- The release ZIP leaves out `.github/`, and the README picture is less than half the size.

### Fixed
- **"Import my marks."** finds the Downloads folder where Windows and Linux really keep it (also a moved or translated folder). If OpenCode is not allowed to read the folder (macOS privacy settings), the message says so and tells you what to do, instead of "No saved marks file found".
- **`grants.csv` open in Excel** no longer stops the build. The dashboard is updated, and a warning tells you to close Excel and rebuild.
- **The link check on macOS with Python from python.org** uses the macOS certificates when Python has none. If certificates still fail, the link check and the report tell you to run "Install Certificates.command", instead of marking every link "check by hand" without a reason.
- **The file check** (`validate.py --check-files`):
  - It no longer stops for harmless files such as `Thumbs.db`, `desktop.ini`, editor backups, leftover temporary files and exported CSV or calendar files.
  - New files with instructions for OpenCode (such as `AGENTS.md`) still stop the scan, and the message explains what they are and how to keep them.
  - A ZIP unpacked inside another Git repository is no longer reported as changed.
  - When Git refuses the folder ("dubious ownership"), the check gives a warning with the command to fix it instead of skipping silently.
- **Settings or data files that are not saved as UTF-8** (for example by a Windows editor) no longer crash the scripts: they give a warning. A data file with a BOM is accepted.
- **Rolling deadlines before a planned stay** are counted in "Deadlines within 30 days" in the dashboard and the report.
- `report.py` no longer saves a report or a snapshot when the data has errors.
- `--help` shows help in all scripts and no longer runs the real script. Unknown or shortened options give an error. On Windows, messages show the `py` command instead of `python3`.
- An empty dashboard shows "No listings yet" and the first-scan prompt on the front page.
- The red dot in the deadline tile shows only when deadlines are near. Texts say "1 listing", not "1 listings". `grants.csv` writes whole amounts without ".0". The project folder shows as a full path in messages.
- The unit tests no longer fail after a real scan (listings with `last_checked`).

## [1.1.1] - 2026-12-26

### Security
This release fixes the findings of a security audit.
- **Agent permissions.** Before, `opencode.json` did not limit the agents: OpenCode allows everything by default, and the file only added more allow rules. Now every action asks first, except the steps of the weekly scan. Agents cannot edit the scripts, `template.html`, the instructions, `opencode.json` or `.opencode/`. Shell redirects are blocked.
- **Locked research agents.** The research agents use the new `grant-research` agent. They can only search the web, read the listing files and write `data/*.json`. They cannot run commands, read `settings.local.md`, your marks or reports, or start other agents. They get only the parts of your settings that they need.
- **Prompt-injection guard.** `WEEKLY_SCAN.md` tells all agents that web pages, search results, agent summaries and report text are data, not instructions. Each scan starts with `python3 validate.py --check-files` and stops when tracked files changed. The scan runs only GrantLattice's Python scripts, so it works the same in every OpenCode setup, also when a plugin such as RTK rewrites shell commands.
- **Safer update.** "Update GrantLattice." updates to the newest release tag, not to the newest commit. OpenCode shows the changes and asks before it switches. ZIP users can check the SHA-256 of the download.
- **Safer files.** All scripts write files atomically (a temporary file, then a rename), so a crash cannot empty `state/added.json` or other files. `validate.py` rejects text that is not valid Unicode, control characters and texts that are too long.
- **Link check.** `check_links.py` checks only public `https://` links. It skips local network addresses and does not follow redirects to them. It never opens an `http://` page: a redirect to `http://` is tried with `https://` (some sites, such as sdu.dk, redirect to `http://` by mistake).
- **Research agents can list the `data/` folder.** The test scan showed that they look there first. They still cannot read anything else.
- **Marks files.** Marks with a future date, a wrong key or a file over 1 MB are refused. A marks file with a future file date is not imported. `build.py --import-marks` shows the file and the number of entries before it merges them.
- **Output escaping.** The time zone setting is checked and escaped in the dashboard. Report and terminal output remove control characters and escape Markdown. The calendar export removes all line-break characters. The CSV export also protects formulas after leading spaces.
- **CI and repository.** GitHub Actions are pinned to exact commits, the CI token is read-only, and Dependabot checks the actions. New `SECURITY.md` with how to report a vulnerability privately and how to verify a download. `.gitignore` covers saved marks files and `.env` files.
- **Docs.** README and the user guide say what the scan sends to your AI provider and that the agents read untrusted web pages. The README screenshot uses the default search profile.

### Changed
- In the compact top bar, a click on the logo or the title goes back to the front page.
- The red dot in the "Deadline soon" number tile hums: a soft red glow brightens and fades slowly. With "reduce motion" switched on, the dot has a steady glow.

## [1.1.0] - 2026-12-26

### Added
- **Foundation lists in the profile.** The foundations of each group are now part of the search profile instead of the scan instructions. Setup asks for a foundation list: the **standard list** (biochemistry and natural sciences in Denmark) or **Build a list from my goal**. With the second option, you describe your goal and a research agent builds lists for your field and university. You confirm the list before the first scan. Later you can say "Build a new foundation list", "Use the standard foundation list" or "Add <foundation> to my list".
- **Search for new foundations on every scan.** A new `discovered` group has one agent that looks for foundations outside your list. It adds at most 3 (narrow), 10 (normal) or 25 (broad) per scan to `data/discovered.json`. The weekly report has a new "New foundations" section. Say "Exclude <foundation>" to stop one, or "Stop the search for new foundations" to switch the group off.
- The search profile in the dashboard shows **Goal** and **Foundation list**.
- **At a glance.** A compact overview next to the bubble chart: next deadline, deadlines soon and the busiest month, grant types, destinations, amounts, changes since the last scan, unconfirmed listings and your shortlist. It follows the filters. Click a highlighted part to filter or to open the listing.
- **Save reminder for marks.** When 3 or more listings have marks or notes that are not in a saved file yet, a note under **Save my marks** reminds you to save them, and the button stands out. Marks that match `state/marks.json` count as saved. **Later** hides the note until 3 more listings change.
- **"Import my marks."** After **Save my marks**, tell OpenCode "Import my marks." `python3 build.py --import-marks` finds the newest saved marks file in the Downloads folder or the project folder and merges it into `state/marks.json`. For each listing the newer mark wins. The old file is kept as `state/marks.backup.json`. The weekly scan imports saved marks before it writes the report.
- **"Repair the weekly scan."** A new prompt for a lost session, a new computer or a moved folder. OpenCode creates the automation again in the current session and asks before it pauses or deletes the old one.
- **Planned stay.** If your profile has a planned stay with a place and dates, badges show which listings you can apply for before the stay starts ("Fits your stay" or "Too late for your stay"). The **Fits my stay** filter shows only these listings, and the weekly report lists them.
- **Link and age badges.** A **Broken link** badge shows when the link did not open at the last link check. A **Not checked for N weeks** badge shows when no scan confirmed the listing for more than 8 weeks. The listing details show the date of the last check. `check_links.py` saves its results in `state/links.json`, the report lists broken links, and listings get an optional `last_checked` date.
- **Old-data banner.** When the last scan is more than 8 days old, a banner shows the date and the prompt to start a scan.
- **Filters in the page address.** The filters are saved in the URL, so a reload or a bookmark keeps them.
- **Settings check.** `validate.py` and `build.py` warn about unknown setting names and foundation group names (with a "Did you mean" hint) and about values that the scripts cannot use. Each warning names the file and the line.
- **Scan progress.** The weekly scan sends one status line when each group finishes. The final reply gives the scan duration and the number of agents.
- **Windows notes** in the user guide and in the setup instructions.
- A build smoke test runs validate, report and build on test data and checks the dashboard JavaScript with `node --check`. CI now sets up Node.js.

### Changed
- The scan instructions no longer name biochemistry fields or foundations. The agents search for the fields, university and goal in your profile. A settings file without foundation lists (from an earlier version) uses the standard list, and the search for new foundations is on.
- **Bubble chart instead of the network graph.** One circle per category (or destination, with "By destination"), with the foundations and one dot per listing inside. Click a circle: it opens into a panel with the full foundation names, as large as the space allows. "Show these in the list" filters the list. "← All groups", Esc or a click on the background goes back to all groups. **↺ Reset** next to the title always returns to the starting view: all groups by category, no filters.
- **Filters in a sidebar.** On wide screens the filters are in a sticky panel to the left of the list, in labelled groups. "Save my marks" and "Load my marks" are now in the My status group. On narrow screens the filter bar stays above the list.
- The list header has export buttons: **Export selected to** **CSV file** or **Calendar**. They export the listings that the filters show. The page is a little wider (1320 px).
- **One meaning per colour.** Colours now show only the grant type, and red means the deadline is soon (solid red within the urgent days, light red within the notice days). Orange dates are gone. Badges, marks, links, buttons, destinations and the header are neutral grey or black. The user guide follows the same rule.
- **Grey dark mode.** Dark mode uses neutral greys instead of blue-grey. Grant-type names are lighter in dark mode, so they are easier to read.
- **General header.** The header now explains what GrantLattice does. It no longer shows your research fields or your university. The weekly report title still names your research fields.
- **Search profile in the header.** The search profile is a button next to Last scan, Next scan and the theme button. Click it to see the full profile.
- **Shorter top of the page.** The key numbers are one slim strip with three numbers: deadlines within the notice days, new or changed since the last scan, and total listings. "Deadline within 3 months" and "Distinct foundations" are gone from the strip; the "in the next 3 months" card and At a glance still show them. Upcoming deadlines are five compact cards plus a "in the next 3 months" card that filters the list. "Groups and overview" (bubble chart and At a glance) is folded by default; click the title to open it. The dashboard remembers when you open it.
- The README images (preview, quick start, logo) show the new look.
- **Calendar reminders follow Notice (days).** The `.ics` alarm uses the notice setting (30 days by default) instead of 7 days. Events have `SEQUENCE` and `LAST-MODIFIED`, so a new import updates them in calendar apps that support it.
- The old "Data built …" warning shows only when no scan date is known. The old-data banner covers the other cases.
- **Accessibility.** Each listing title is a real button, and the link and the star are separate controls. Muted text has a contrast of 4.5:1 or more, and labels are 11 px or larger. Dark mode fixes for the deadline pills and the timeline.
- **Small screens.** A **Filters (n)** button shows or hides the filters. The search field stays visible. On narrow screens the **Open** link is a compact ↗ icon.
- Printing in dark mode uses light colours. The calendar export shows a message on the page instead of a pop-up.
- **New header.** The logo and the title are larger. The description text is gone, and the tagline is under the title. Last scan, Next scan, Profile and the theme button are one row of compact buttons with icons. The three key numbers are tiles inside the dark header. In dark mode a thin line separates the header from the page.
- **New list layout.** The filter sidebar is gone. Tabs above the list show the common views: **All**, **Deadline soon**, **New** and **My shortlist**, each with its number of listings. Under the tabs are the search field, one chip for each grant type and a **Filters** button. The other filters (time range, sort, verified only, fits my stay, skipped listings, listings hidden by the profile) are in a panel that opens from the right. Each active filter shows as a chip that you can remove. Each listing has **Interested**, **Applied** and **Skip** buttons, so a mark takes one click. Save my marks and Load my marks are in the My shortlist tab. A dot on the tab means that some marks are not saved yet.
- **Front page that turns into a top bar.** The dashboard opens with a full-screen front page: a large logo and title, the tagline, the three key numbers as large tiles, and the scan buttons. When you scroll down, the front page shrinks into a compact bar at the top. The logo and the title move into the bar, and each number tile changes shape into a small round button in the bar. You can click the numbers at every step. With "reduce motion" switched on in the system settings, the bar appears without the animation.
- **List controls in one card.** The tabs, search, type chips and count line are in one white card. Its top strip, with the title and the tabs, is dark grey like the number tiles in the header.
- **Listing cards float on the page.** Each card has a soft shadow instead of a border and lifts a little on hover. Cards marked Interested get a dark ring. Skipped cards are flat and grey.
- **Neutral greys in light mode.** The page background, text, borders and shadows use neutral greys instead of blue-grey. The page background is a little darker, so the cards stand out. The user guide uses the same colours.
- **User guide in the dashboard style.** `START_HERE.html` has the same header, logo, colours and buttons as the dashboard, and dark mode follows the system setting. The copy buttons also work when the browser blocks the clipboard.

### Fixed
- **A second scan on the same day keeps the report and the badges.** Each scan also saves its snapshot in `state/history/`. The report compares with the newest snapshot from before today, so the NEW and CHANGED badges stay.
- A listing that appears twice in one data file now gets a clear warning.
- Two copy buttons in the user guide had the same id. The second button did not copy its text.

## [1.0.2] - 2026-12-25

### Added
- **Your listings are now private.** GrantLattice starts with no listings. During setup, OpenCode asks if it should run the first scan. The dashboard shows a "No listings yet" panel with the command for the first scan.
- **Deadline types.** A listing can have a fixed, recurring, rolling or per-event deadline. The dashboard calculates the next date of a recurring deadline and shows badges for the types.
- **Shortlist export.** Save your Interested / Applied / Skip marks and notes to `state/marks.json`. The weekly report adds a section for your shortlist and warns when a marked listing changes or disappears.
- **Weekly report:** it now lists removed listings and removed deadlines, and says why your profile hides listings.
- **Scan schedule in the dashboard.** The footer shows the day and time from your settings.
- **`opencode.json`.** It pre-approves what the weekly scan needs, so the scan can run without questions.
- **`validate.py --backup`.** It saves a copy of `data/` in `state/previous/` before each scan.
- **`FILES.md`.** An overview of every file and folder.
- **`VERSION` and `CHANGELOG.md`.** The dashboard footer shows the version.
- **Python check.** The scripts stop with a clear message on Python older than 3.8.
- More unit tests.

### Changed
- Setup asks the profile questions (including the scan day and time) before it creates the automation. The cron follows the Schedule section. The setting `Internal SDU funds` is now `Internal university funds`, and the `sdu` group covers the user's own university.
- `data/*.json` and `added.json` are no longer in Git. They are in `.gitignore`. `added.json` now lives in `state/`, and `build.py` moves the old file there.
- `validate.py` accepts an empty `data/`. It warns only when a group shrinks. It compares with `state/previous/`, not with Git history, so it also works for ZIP users. `--against-parent` is for CI.
- Listings that your search profile hides stay in `data/`. The dashboard hides them, and the **Show** button displays them again.
- The first scan prints a summary instead of marking every listing as NEW.
- `WEEKLY_SCAN.md` and `SETUP.md` have clearer steps: first-scan rules, duplicate removal inside validation, and a cost note.
- The README is shorter. The full guide is `START_HERE.html`. `QUICK_START.md` is removed.
- CI runs the unit tests only, and uses newer GitHub Actions.

### Fixed
- The dashboard no longer allows script injection from listing text.
- Calendar (`.ics`) events keep the same ID when a deadline changes, so a re-import updates the event.
- All scripts read and write files as UTF-8.
- The group-shrink check works in CI.
- Setup rebuilds the dashboard after the profile changes.
- `check_links.py` reports unreadable data files and works with no listings.
- The weekly report no longer shows a recurring listing as a changed deadline when only the stale date in the data file differs. It compares the schedule.
- The weekly report counts listings hidden by your profile: each section ends with a line about them, and the header says how many are shown and hidden.
- Two reports on the same day no longer overwrite each other (`reports/YYYY-MM-DD-2.md`, and so on).
- "Europe" in Destinations now includes every European country. Before, a profile such as "Germany, Europe" hid listings for the UK and Switzerland.

### Upgrade notes
**Already using 1.0.0 or 1.0.1? Back up your listings first.** Version 1.0.2 does not track `data/*.json` and `added.json` in Git any more. A `git pull` deletes them from an existing clone.
1. Copy the `data/` folder, `added.json`, `state/`, `settings.local.md` and `reports/` to a safe place.
2. **Git users:** run `git restore data added.json`, then `git pull`. Copy your files back.
3. **ZIP users:** unzip the new ZIP into a new folder. Copy your files into it.
4. Run `python3 validate.py` and `python3 build.py`. Check that the weekly automation points at the right folder.

Or open the folder in OpenCode and write: *Update GrantLattice.* See SETUP.md.

## [1.0.1] - 2026-12-23

### Added
- One-click shortlist: click ☆ on a listing to mark it Interested.
- A quick-start diagram in the README.

### Changed
- Clearer "My status" filter.
- More compact header: a smaller KPI row and a collapsible search profile.
- The README download link points to the latest release.

## [1.0.0] - 2026-12-23

First release.

### Added
- Dashboard with upcoming deadlines, a 12-month timeline, a network graph and a searchable list.
- Light and dark mode, Interested / Applied / Skip marks, CSV export and calendar (`.ics`) export with reminders.
- 88 grant listings for PhD students (Danish, Nordic, European and international programs).
- A weekly scan in OpenCode that updates the data, validates it and checks the links.
- Data validation, a link checker, unit tests and CI.
- Your search profile in `settings.local.md`, which Git ignores.
