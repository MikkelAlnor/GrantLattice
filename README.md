<h1><img src="docs/logo.svg" alt="" width="44" align="absmiddle">&nbsp;GrantLattice</h1>

[![Buy me a coffee](https://img.shields.io/badge/Buy%20me%20a%20coffee-FFDD00?logo=buymeacoffee&logoColor=black)](https://buymeacoffee.com/mikkelalnor)

**Find grants for your PhD. Get a weekly report on new listings and upcoming deadlines.**

GrantLattice collects grants that PhD students can apply for and shows them in an interactive dashboard in your browser. Every week, [OpenCode](https://opencode.ai) runs a weekly scan: AI agents check the foundations' websites and update your listings. GrantLattice starts with no listings. The first scan collects them for your own search profile.

<p align="center"><img src="docs/preview.png?v=7" alt="GrantLattice dashboard showing summary counts, upcoming grants and a deadline grid by grant type and month. The selected December cell shows two research stay grants." width="100%"></p>

<p align="center"><img src="docs/worldmap.png?v=1" alt="Groups and overview, by destination: a world map with one marker for each destination. Each marker shows the flag and the number of listings, for example 19 in Europe, 12 in Denmark and 11 in USA/Canada. An At a glance card next to the map sums up the listings." width="100%"></p>

## Quick start

▶ **Watch the setup video (1 minute):**

https://github.com/user-attachments/assets/2007c0bc-635b-4fd3-996c-82f429814fd6

<details>
<summary><b>Show the quick start as a picture</b></summary>
<br>
<p align="center"><img src="docs/quickstart.svg?v=3" alt="Quick start: 1. Download the project with git clone or as a ZIP. 2. In OpenCode, open the GrantLattice folder, start a session and type 'Read SETUP.md. Configure the weekly scan.' Keep this session. 3. At the end of setup, OpenCode asks if it should run the first scan now (10–20 minutes). 4. Open dashboard.html in your browser. Then every Monday at 07:00 by default, AI agents check the foundation websites, update the data and dashboard, and send a report to your OpenCode session." width="100%"></p>
</details>

1. Download the project: `git clone https://github.com/MikkelAlnor/GrantLattice.git`, or the ZIP from the [latest release](https://github.com/MikkelAlnor/GrantLattice/releases/latest). A new terminal starts in your home folder, so `git clone` creates the folder `GrantLattice` there.
2. Open the `GrantLattice` folder (the folder that contains `SETUP.md`) in the [OpenCode](https://opencode.ai) desktop app and start a new session.
3. Type: `Read SETUP.md. Configure the weekly scan.`
4. Answer the questions about your field, planned stay and grant types, or skip them. Choose the standard foundation list, or describe your goal and let OpenCode build a list for you. Keep this session.
5. Say yes when OpenCode asks to run the first scan (10–20 minutes).
6. Open `dashboard.html` in your browser.

You need the OpenCode desktop app (OpenCode 2 or newer) with a model that can search the web, and Python 3.9 or newer. If you installed Python just now, restart OpenCode. On Windows, use `py` or `python` instead of `python3`. If you lose the session, or move to a new computer or folder, write "Repair the weekly scan." in a new session. **For the full guide, open [`START_HERE.html`](START_HERE.html) from the downloaded folder in your browser.**

## What you get

| Feature | What it does |
|---|---|
| **Front page** | The dashboard opens with a front page: the three key numbers (deadlines in the next 30 days, new and changed listings, total) and the scan dates. When you scroll down, the front page shrinks into a compact bar at the top, and the numbers become small buttons in it. Click a number to filter the list. |
| **Upcoming deadlines** | The next five deadlines as cards. Click a card for the details. |
| **12-month deadline grid** | Compare deadlines by grant type and month. Select a count to see dates, funders and maximum awards, then select a grant to open its details. The grid and totals follow your filters. |
| **Groups and overview** | Explore foundations by category in the bubble chart, or by destination on a world map. Click a group to see all foundation names. An *At a glance* card sums up the listings shown. |
| **Searchable list** | Tabs for the common views: All, Deadline soon, New and My shortlist. Search, click a grant type, or open *Filters* for destination, time range, sort and more. Each listing links to the official website. Export the selection to CSV or to a calendar file (`.ics`). |
| **Your shortlist** | Mark listings as Interested, Applied or Skip with one click, and add notes. The *My shortlist* tab shows your marked listings. To keep them, click *Save my marks* and write "Import my marks." in your OpenCode session. OpenCode adds them to `state/marks.json`. The dashboard reminds you when marks are not saved yet. |
| **What changed** | `NEW` and `CHANGED DEADLINE` badges show what the latest scan changed. |
| **Deadline types** | Badges show listings with recurring or rolling deadlines. |
| **Planned stay** | If your profile has a planned stay, badges show which listings you can apply for before the stay starts. The *Fits my stay* filter (under *Filters*) shows only these listings. |
| **Search profile** | The *Profile* button in the header shows the search your listings follow. |
| **Clear colours** | Each colour shows a grant type. Red means the deadline is soon. Light and dark mode. |
| **Weekly scan** | Every Monday at 07:00 by default, AI agents check the foundations on your list and look for new foundations that match your profile. You get a report on new foundations, new listings, changed deadlines and deadlines in the next 30 days. If the computer had no internet at the scan time, a second automation starts the scan again when it is online. |
| **Your foundation list** | Use the standard list (biochemistry and natural sciences in Denmark), or describe your goal during setup and OpenCode builds a list for your field and university. |

Grant types: research stays abroad, conferences, courses and summer schools, PhD scholarships and project costs. Coverage: Danish, Nordic, European and international programs, plus internal university funds. The default search profile is biochemistry and natural sciences at SDU. You can change the field and the university by telling OpenCode. Listings that your search profile excludes stay in your data. The dashboard hides them, and the **Show** button displays them again.

Always check the deadline, amount and requirements on the foundation's official website before you apply. The dashboard marks a listing as *unverified* when no official source confirms it.

## Privacy

Your listings, dashboard, search profile, shortlist and reports stay on your computer. Git ignores `data/`, `state/`, `reports/` and `settings.local.md`.

The weekly scan uses your AI provider through OpenCode. It sends your search profile (research fields, university, PhD status, planned stay, destinations and grant types), the search queries and the web pages that the agents read. GrantLattice does not send your files anywhere else. After a scan failed because the computer had no internet, `retry_scan.py` checks the connection with one request to `models.opencode.ai`, the server that OpenCode itself uses for its model list. The request sends no data.

The AI agents read web pages that anyone can write. A page can contain hidden instructions for an AI. GrantLattice tells the agents to treat web pages as data. `opencode.json` limits what the agents can do:
- Every action asks for approval, except the steps that the weekly scan needs.
- The research agents (`grant-research`) can read web pages and write `data/*.json`. They cannot run commands or read `settings.local.md`, `state/` or `reports/`.
- The main session cannot fetch web pages. It cannot edit the scripts, `template.html`, the instructions, `opencode.json` or `.opencode/`.
- Each scan starts with a file check (`python3 validate.py --check-files`). If GrantLattice files changed, the scan stops.

No protection is complete. If OpenCode asks for approval, approve only commands that the GrantLattice files describe. Updates use the newest version of `main`, and OpenCode shows you the changes first.

## Cost

GrantLattice is free. The AI models cost money. The weekly scan runs up to 8 research agents in parallel: 5 on a small model and 3 on a mid-size model from your AI provider, for example Claude Haiku and Sonnet, or Gemini Flash and Pro. If the provider has no models of these sizes, the scan uses the model of the session. One real scan with 7 agents on Claude Haiku and Sonnet (2026-12-23, before the search for new foundations existed) used about 1.8 million cached input tokens, 0.3 million cache-write tokens and 30,000 output tokens. The agent that looks for new foundations and the coordinating session add more.

- With pay-as-you-go API pricing, a weekly scan with these models costs roughly USD 1–3. It costs more if the coordinating session uses a large model. Other providers and models can cost more or less. The first scan can cost more, because it builds every list from scratch.
- With a subscription plan, the scan counts toward the usage limits of the plan.

These numbers are estimates. The usage page of your provider shows the real cost.

## For advanced users

Users do not need these scripts. OpenCode runs them.

| Script | Purpose |
|---|---|
| `python3 build.py` | Builds `dashboard.html` and `grants.csv` from `data/`. |
| `python3 build.py --import-marks` | Merges the newest saved marks file from the Downloads folder or the project folder into `state/marks.json`. Then builds the dashboard. `--import-marks PATH` merges the file at `PATH`. The environment variable `GRANTLATTICE_DOWNLOADS` sets a different Downloads folder. |
| `python3 report.py` | Compares `data/` with the last snapshot and writes the report to `reports/`. |
| `python3 validate.py` | Checks the data files and the settings. `--backup` saves a copy before a scan. |
| `python3 check_links.py` | Checks that every link still opens. |
| `python3 retry_scan.py` | Starts the weekly scan again after it failed because the computer had no internet. The automation *Retry weekly scan – GrantLattice* runs it every 30 minutes. `--dry-run` shows what it would do. |

See [`FILES.md`](FILES.md) for the file overview. The listing schema is in [`WEEKLY_SCAN.md`](WEEKLY_SCAN.md). `settings.md` holds the default search profile, the standard foundation list and the definition of the search scope. Scripts use `settings.local.md` instead when it exists. The version number is in `VERSION`, and `CHANGELOG.md` lists the changes.

## Contributing

Run the tests before you open a pull request:

```bash
python3 -m unittest discover -s tests
```

GitHub runs the same tests on every push. Listings are per user and Git does not track them, so a pull request does not add files to `data/`. The listing schema is in `WEEKLY_SCAN.md` and the checks are in `validate.py`.

## License

GrantLattice is available under the [MIT License](LICENSE).
