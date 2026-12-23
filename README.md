<h1><img src="docs/logo.svg" alt="" width="44" align="absmiddle">&nbsp;GrantLattice</h1>

**Find grants for your PhD. Get a weekly report on new listings and upcoming deadlines.**

GrantLattice collects grants that PhD students can apply for and shows them in an interactive dashboard in your browser. Every week, [OpenCode](https://opencode.ai) checks the foundations' websites and updates the data. The dashboard, search profile and reports stay on your computer unless you choose to share them.

| Grant types | Coverage |
|---|---|
| Research stays abroad · Conferences · Courses and summer schools · PhD scholarships · Project costs | Danish, Nordic, European and international programs, plus internal university funds |

<p align="center"><img src="docs/preview.png" alt="GrantLattice dashboard: key numbers, upcoming deadlines and a 12-month timeline" width="100%"></p>

---

## Quick start

```mermaid
%%{init: {"theme":"base","themeVariables":{"fontFamily":"Arial, Helvetica, sans-serif","fontSize":"15px","lineColor":"#334155","edgeLabelBackground":"#ffffff","primaryTextColor":"#172554"},"flowchart":{"curve":"basis","nodeSpacing":32,"rankSpacing":36,"padding":18,"htmlLabels":true}}}%%
flowchart LR
    subgraph T["1. Download – option A: 💻 Terminal"]
        A1t["<div style='width:310px;height:120px;text-align:left;font-family:Arial,sans-serif;line-height:1.6'>⌨️ <b>Type in terminal:</b><br/><br/><code>git clone https://github.com/<br/>MikkelAlnor/GrantLattice.git<br/>~/GrantLattice</code></div>"]
    end
    subgraph F["1. Download – option B: 📁 Finder"]
        A2["<div style='width:310px;height:120px;font-family:Arial,sans-serif;line-height:1.6'><b>Download ZIP</b><br/><br/>Double-click to extract.<br/>Move to your home folder.</div>"]
    end
    subgraph F2["🌐 Browser"]
        C["<div style='width:200px;font-family:Arial,sans-serif;line-height:1.6'><b>3. Open dashboard</b><br/><br/><code>dashboard.html</code></div>"]
    end
    subgraph O["🤖 OpenCode"]
        B1["<div style='width:200px;font-family:Arial,sans-serif;line-height:1.6'><b>2. Open project</b><br/><br/>Select the GrantLattice folder.<br/>Start a new session.</div>"]
        B2["<div style='width:250px;text-align:left;font-family:Arial,sans-serif;line-height:1.6'>💬 <b>Type in chat:</b><br/><br/><code>Read SETUP.md.<br/>Configure the weekly scan.</code></div>"]
        D["<div style='width:250px;text-align:left;font-family:Arial,sans-serif;line-height:1.6'><b>4. Test scan · optional</b><br/>💬 Type in chat:<br/><br/><code>Run the weekly scan as<br/>described in WEEKLY_SCAN.md.</code></div>"]
        E["<div style='width:200px;font-family:Arial,sans-serif;line-height:1.6'>🔄 <b>Monday · 07:00</b><br/><i>(default, configurable)</i><br/><br/>AI agents update the data.</div>"]
        R["<div style='width:200px;font-family:Arial,sans-serif;line-height:1.6'>📬 <b>Weekly report</b><br/><br/>In the same chat session.</div>"]
    end

    A1t -- "option A" --> B1
    A2 -- "or option B" --> B1
    B1 --> B2 --> C
    B2 -.-> D
    B2 -. scheduled .-> E --> R
    E -. rebuilds .-> C

    classDef step fill:#ffffff,stroke:#1e40af,stroke-width:2px,color:#0f172a,rx:12,ry:12
    classDef auto fill:#dcfce7,stroke:#15803d,stroke-width:2px,color:#052e16,rx:12,ry:12
    classDef type fill:#020617,stroke:#22c55e,stroke-width:2.5px,color:#ffffff,rx:12,ry:12
    class A2,B1,C step
    class A1t,B2,D type
    style D stroke-dasharray:5 4
    class E,R auto
    style T fill:#e2e8f0,stroke:#334155,stroke-width:2px,color:#0f172a,rx:18,ry:18
    style F fill:#bae6fd,stroke:#0369a1,stroke-width:2px,color:#082f49,rx:18,ry:18
    style F2 fill:#fed7aa,stroke:#c2410c,stroke-width:2px,color:#431407,rx:18,ry:18
    style O fill:#ede9fe,stroke:#6d28d9,stroke-width:2px,color:#2e1065,rx:18,ry:18
    linkStyle default stroke:#334155,stroke-width:2px
```

**You need:** the [OpenCode](https://opencode.ai) desktop app with an AI model that can search the web, and Python 3. Python is not guaranteed to be preinstalled on current macOS versions; install it from [python.org](https://www.python.org/downloads/) if `python3 --version` does not work. No Python packages are required.

**1. Download the project**

```bash
git clone https://github.com/MikkelAlnor/GrantLattice.git ~/GrantLattice
```

Without Git: download `GrantLattice.zip` from the [latest release](https://github.com/MikkelAlnor/GrantLattice/releases/latest) and extract it into your home folder. The ZIP also includes a ready-built `dashboard.html`.

**2. Set up OpenCode (about 5 minutes)**

Open OpenCode → **Open project** → select the `GrantLattice` folder → start a new session, and write:

```
Read SETUP.md. Configure the weekly scan.
```

Answer the questions about your field, planned stay and grant types, or skip them. OpenCode builds the dashboard, schedules the weekly scan and shows when the next scan runs.

> [!IMPORTANT]
> **Keep this session.** OpenCode sends the weekly reports to it.

**3. Open the dashboard**

Open `dashboard.html` in your browser. To check the data before rebuilding, run `python3 validate.py`; then run `python3 build.py`.

**4. Run a test scan (optional, 10–20 minutes)**

```
Run the weekly scan as described in WEEKLY_SCAN.md.
```

---

## Not at SDU or not in natural sciences?

The default profile is biochemistry, molecular biology and natural sciences at the University of Southern Denmark (SDU). **You can change both the field and the university.** Just write what you want in the OpenCode session:

> I am a PhD student in history at Aarhus University. Search for humanities grants instead of natural sciences grants. Exclude internal SDU funds. Search broadly for relevant foundations.

> I will visit the USA for 4 months in autumn 2027. Find grants for this research stay. Exclude PhD scholarships because I am already enrolled.

---

## What you get

| Feature | What it does |
|---|---|
| **Upcoming deadlines** | Your search profile, the next deadlines as cards, and counts of deadlines within 30 days and 3 months, new listings and foundations. Countdowns use today's date, so they stay correct between scans. |
| **Light and dark mode** | Click **Dark mode** / **Light mode** at the top. The dashboard starts in your system's mode and remembers your choice in this browser. |
| **12-month timeline** | One dot per listing, grouped by grant type. Dot size shows the maximum amount. |
| **Network graph** | Shows how foundations and listings connect, by foundation, category or destination. Click a foundation to filter the list. |
| **Searchable list** | Search and filter by foundation, country, field, time range or category. Each listing shows the amount, requirements and duration, with a link to the official website. Export the current selection to CSV for Excel, or to a calendar file (`.ics`) with a reminder 7 days before each deadline. |
| **Your shortlist** | Click ☆ on a listing to mark it **Interested**, or open a listing and mark it **Interested**, **Applied** or **Skip**. Filter the list with *My status*. Skipped listings are dimmed. The marks are saved only in your browser. |
| **What changed** | `NEW` marks listings found in the latest scan. `CHANGED DEADLINE` marks a deadline that was added or changed. Use **New/changed only** to see only these. |
| **Data checks** | Each scan runs `validate.py`, which checks every listing and warns if a foundation group suddenly shrinks, and `check_links.py`, which finds broken links. The same checks run on GitHub for every push. |
| **Weekly scan** | Every Monday at 07:00 by default (you can change the day and time), AI agents check the official websites, update deadlines and amounts, find new listings and rebuild the dashboard. You get a short report on new grants, changed deadlines and deadlines in the next 30 days. |

---

## Daily use

| Task | Action |
|---|---|
| See all grants | Open `dashboard.html`. |
| Find grants for one country | Type the country in the search field, or select *By destination* in the network graph. |
| Read the weekly report | Open the OpenCode session or the `reports/` folder. |
| Change the search | *"I will visit Japan for 3 months in spring 2027."* or *"Include only conferences and courses."* |
| Search more broadly | *"Search more broadly. Find new foundations outside the current list."* |
| Change notifications | *"Notify me 60 days before each deadline."* |
| Change the scan day or time | *"Run the weekly scan on Fridays at 09:00."* |
| Pause or resume the scan | *"Pause the weekly scan."* / *"Resume the weekly scan."* |

> [!NOTE]
> Your computer and OpenCode must be running on Monday morning. If a scan is missed, it runs the next time OpenCode starts.

> [!WARNING]
> Always check the deadline, amount and requirements on the foundation's official website before you apply. Many travel grants require an application before departure.

---

## Search settings

Your search profile is in `settings.local.md`. Git ignores this file, so your field, university and travel plans stay on your computer and never reach GitHub. `settings.md` holds the shared defaults, and the scripts use it only when `settings.local.md` does not exist. During setup, OpenCode copies the defaults to `settings.local.md` and fills in your answers.

You don't need to edit either file: tell OpenCode what to change, and it updates `settings.local.md` and shows you the changes. Changes apply from the next scan. The dashboard header and categories follow your profile. The dashboard filters only hide listings; they don't change the search.

### Dashboard tools

- **Calendar export:** filter the list first, then click **Export to calendar (.ics)**. The file has one all-day event for each listing shown that has a known deadline, with a reminder 7 days before. Open it with Apple Calendar, Google Calendar or Outlook. Exporting again later adds updated events instead of duplicates.
- **Shortlist:** your Interested / Applied / Skip marks are saved in this browser only. They are lost if you clear the browser data, and they don't follow you to another browser or computer.
- **Manual checks:** run `python3 validate.py` to check the data and `python3 check_links.py` to check the links. Neither script changes your data.

<details>
<summary><b>Profile</b></summary>

| Setting | Meaning | Default |
|---|---|---|
| **Research fields** | Fields the grants must support. Grants open to all fields are always included. | Biochemistry, molecular biology, biomedicine, cell biology, microbiology, structural biology, general natural sciences |
| **University / faculty** | Used to find internal funds and graduate school programs. | SDU – Faculty of Science and Faculty of Health Sciences |
| **PhD status** | Enrolled, or seeking a PhD scholarship. | Enrolled students and prospective PhD students |
| **Planned stay** | Country, dates and duration. Matching programs get priority, and the report notes whether you can meet the deadline before departure. | Not specified |

</details>

<details>
<summary><b>What to include</b></summary>

| Setting | Values | Default |
|---|---|---|
| **Grant types** | Research stay abroad, Conference/travel, Course/summer school, PhD scholarship, Project costs, Other | All |
| **Destinations** | Countries or regions | Worldwide |
| **Stay duration** | A few days to 12 months | All |
| **Internal SDU funds** | yes / no | yes |
| **Grants that require membership** (e.g. a professional society) | yes / no | yes |
| **Minimum amount** | Amount in DKK | None |
| **Search scope** | *narrow* – update only known foundations<br>*normal* – also find new listings within the foundation groups<br>*broad* – actively search for new grants, e.g. via Legatbogen.dk | normal |

</details>

<details>
<summary><b>Foundation groups</b></summary>

A separate AI agent searches each group. You can turn each group on or off.

| Group | Scope |
|---|---|
| `dk_major` | Major Danish foundations, e.g. Knud Højgaard, William Demant/Oticon, Hede Nielsen |
| `dk_grants` | Smaller Danish grants and professional societies |
| `sdu` | SDU graduate schools and faculties, Odense University Hospital (OUH), Region of Southern Denmark |
| `phd_project` | PhD scholarships and project costs, e.g. disease research foundations and DDSA |
| `bilateral` | Country-specific programs, e.g. Fulbright, DAAD, JSPS, Sasakawa |
| `eu` | Erasmus+, COST, EMBO, FEBS, FEMS, Instruct and others |
| `international` | Boehringer Ingelheim Fonds, Company of Biologists, Biochemical Society, Keystone and others |

</details>

<details>
<summary><b>Other settings and examples</b></summary>

- **Foundations to always include** – kept regardless of the other filters.
- **Foundations to exclude** – removed from the list.
- **Notice (days)** – how early the report warns about a deadline. Default: 30 days.

Example requests:

```
I will visit the USA for 4 months in autumn 2027. Find grants only for this stay.
Exclude PhD scholarships. I am already employed.
Include only conferences and courses.
Exclude internal SDU funds.
Always include the Knud Højgaard Foundation.
Exclude grants below DKK 5,000.
Search more broadly.
Notify me 60 days before each deadline.
```

</details>

---

## Project files

<details>
<summary>Show file overview</summary>

| File | Purpose |
|---|---|
| `dashboard.html` | Interactive dashboard, generated by `build.py` |
| `grants.csv` | The same data for Excel, generated by `build.py` |
| `data/*.json` | Grant data, one file per foundation group |
| `settings.local.md` | Your private search profile (ignored by Git) |
| `settings.md` | Shared default profile, used when `settings.local.md` is missing |
| `added.json` | The date each listing first appeared |
| `build.py` | Builds the dashboard and CSV from `data/` |
| `report.py` | Compares the data with last week's snapshot and writes the report |
| `validate.py` | Checks the data files: required fields, categories, dates, HTTPS links, duplicates, and sudden drops in a group |
| `check_links.py` | Checks that every listing's link still opens |
| `tests/`, `.github/workflows/ci.yml` | Unit tests. GitHub runs them and `validate.py` on every push |
| `template.html` | Dashboard template |
| `SETUP.md`, `WEEKLY_SCAN.md` | Instructions for OpenCode |
| `START_HERE.html`, `QUICK_START.md` | Setup and quick-start guides |

AI agents collect the data from the foundations' official websites. The dashboard marks a listing as *unverified* when no official source confirms it.

</details>

---

## License

GrantLattice is available under the [MIT License](LICENSE).
