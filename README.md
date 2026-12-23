# GrantSeeker

**Find grants for your PhD. Get weekly updates about new listings and upcoming deadlines.**

GrantSeeker lists grants that PhD students can apply for:
- Research stays abroad.
- Conferences.
- Courses and summer schools.
- PhD scholarships and project costs.

An interactive dashboard shows all listings locally in your browser. A weekly scan in [OpenCode](https://opencode.ai) updates the data.

The default profile focuses on biochemistry, molecular biology and natural sciences at the University of Southern Denmark (SDU). **You can change both the research field and the university.** For example, you can search for humanities, social sciences or law. The search also includes Danish, Nordic, European and international programs open to all fields.

Write in the OpenCode session to change the search profile. Example:

> I am a PhD student in history at Aarhus University. Search for humanities grants instead of natural sciences grants. Exclude internal SDU funds. Search broadly for relevant foundations.

You can also search for a specific stay:

> I will visit the USA for 4 months in autumn 2027. Find grants for this research stay. Exclude PhD scholarships because I am already enrolled.


<table>
<tr>
<td width="50%"><img src="docs/overview.png" alt="Dashboard overview" width="100%"></td>
<td width="50%"><img src="docs/listings.png" alt="Grant listings" width="100%"></td>
</tr>
<tr>
<td width="50%"><img src="docs/timeline.png" alt="Deadline timeline" width="100%"></td>
<td width="50%"><img src="docs/network.png" alt="Network of foundations and listings" width="100%"></td>
</tr>
</table>

---

## Features

### Upcoming deadlines

The dashboard shows your current search profile and cards with upcoming deadlines. It also shows these counts:
- Deadlines within 30 days.
- Deadlines within 3 months.
- New listings.
- Foundations.

### Timeline for the next 12 months

Each dot represents one listing. Its size shows the maximum amount. The timeline groups listings by grant type to show periods with many deadlines.


### Network graph

See how foundations and listings connect. Group the graph by foundation, category or destination. Click a foundation to filter the list.


### Searchable list

Search by foundation, program, country or research field. Filter by time range, category, new or changed listings, and verified listings. Export your selection to a CSV file for Excel.

Each listing shows the amount, eligibility requirements and duration. It also links directly to the foundation's official website.


### Weekly scan

Every Monday at 07:00, OpenCode starts several AI agents. The agents:
1. Check the foundations' official websites.
2. Update deadlines and amounts.
3. Find new listings.
4. Rebuild the dashboard.

You receive a short report with:
- New grants.
- Changed deadlines.
- Deadlines within the next 30 days.

---

## Installation

### Requirements

- **[OpenCode](https://opencode.ai)** desktop app with an AI model that can search the web. The automatic weekly scan works only in OpenCode.
- **Python 3**, included with macOS. No Python packages are required.
- **Git** (optional).

### 1. Download the project

```bash
git clone https://github.com/MikkelAlnor/GrantSeeker.git ~/GrantSeeker
```

Without Git:
1. Click **Code → Download ZIP** at the top of the repository page.
2. Extract the archive into your home folder.

### 2. Configure OpenCode (about 5 minutes)

1. Open OpenCode.
2. Click **Open project**.
3. Select the `GrantSeeker` folder.
4. Start a new session.
5. Write:
   ```
   Read SETUP.md. Configure the weekly scan.
   ```
6. Answer the questions about your research field, planned stay and grant types. You can also skip the questions.

OpenCode builds the dashboard and creates the weekly scan. It then shows the time of the next scan.

> **Keep the session.** OpenCode sends the weekly reports to this session.

### 3. Open the dashboard

Open `dashboard.html` in your browser. OpenCode builds this file during setup, so the repository does not include it. You can also build it yourself:

```bash
python3 build.py
```

### 4. Run a test scan (optional)

Write in the OpenCode session:

```
Run the weekly scan as described in WEEKLY_SCAN.md.
```

A scan usually takes 10–20 minutes.

---

## Daily use

| Task | Action |
|---|---|
| See all grants | Open `dashboard.html`. |
| Find grants for one country | Enter the country in the search field, or select *By destination* in the network graph. |
| Read the weekly report | Open the OpenCode session or the `reports/` folder. |
| Change the search | Write in the session. Example: *"I will visit Japan for 3 months in spring 2027."* or *"Include only conferences and courses."* |
| Search more broadly | *"Search more broadly. Find new foundations outside the current list."* |
| Change notifications | *"Notify me 60 days before each deadline."* |
| Pause or resume the scan | *"Pause the weekly scan."* / *"Resume the weekly scan."* |

---

## Search settings

The file `settings.md` controls the weekly search. You do not need to edit it yourself. Write the changes you want in the OpenCode session. OpenCode updates the file and shows the changes.

The changes apply from the next scan. The dashboard shows the current search profile at the top.

### Profile

| Setting | Meaning | Default |
|---|---|---|
| **Research fields** | Fields that the grants must support. Always include grants open to all fields. | Biochemistry, molecular biology, biomedicine, cell biology, microbiology, structural biology and general natural sciences |
| **University / faculty** | Used to find internal funds and graduate school programs. | SDU – Faculty of Science and Faculty of Health Sciences |
| **PhD status** | Whether you are enrolled or seeking a PhD scholarship. | Enrolled students (all years) and prospective PhD students |
| **Planned stay** | Country, dates and duration. Agents prioritize matching programs and note whether you can meet the deadline before departure. | Not specified |

### What to include

| Setting | Values | Default |
|---|---|---|
| **Grant types** | Research stay abroad, Conference/travel, Course/summer school, PhD scholarship, Project costs, Other | All |
| **Destinations** | Countries or regions | Worldwide |
| **Stay duration** | A few days to 12 months | All |
| **Internal SDU funds** | yes / no | yes |
| **Grants that require membership**, for example in a professional society | yes / no | yes |
| **Minimum amount** | Amount in DKK. Exclude smaller grants. | None |
| **Search scope** | *narrow*, *normal* or *broad* | normal |

**Search scope:**
- **narrow:** Update only foundations already on the list.
- **normal:** Update known foundations. Find relevant new listings within the foundation groups.
- **broad:** Search actively for new grants and programs outside the known groups, for example through Legatbogen.dk.

### Foundation groups

A separate AI agent searches each group. You can enable or disable each group.

| Group | Scope |
|---|---|
| `dk_major` | Major Danish foundations, including Knud Højgaard, William Demant/Oticon and Hede Nielsen |
| `dk_grants` | Smaller Danish grants and professional societies |
| `sdu` | SDU graduate schools and faculties, Odense University Hospital (OUH) and the Region of Southern Denmark |
| `phd_project` | PhD scholarships and project costs, including disease research foundations and DDSA |
| `bilateral` | Country-specific programs, including Fulbright, DAAD, JSPS and Sasakawa |
| `eu` | Erasmus+, COST, EMBO, FEBS, FEMS, Instruct and others |
| `international` | Boehringer Ingelheim Fonds, Company of Biologists, Biochemical Society, Keystone and others |

### Other settings

- **Foundations to always include:** Include these foundations regardless of the other filters.
- **Foundations to exclude:** Remove these foundations from the list.
- **Notice (days):** How early the report warns about a deadline. The default is 30 days.

### Example changes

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

Use the filters in `dashboard.html` to hide listings in the dashboard. These filters do not change the search.

> **Note:** Your computer and OpenCode must be on Monday morning. If a scheduled scan does not run, it starts when OpenCode next starts.

> **Always check** the deadline, amount and requirements on the foundation's official website before you apply. Many travel grants require an application before departure.

---

## Project files

| File | Purpose |
|---|---|
| `dashboard.html` | Interactive dashboard, generated by `build.py` |
| `grants.csv` | The same data for Excel, generated by `build.py` |
| `data/*.json` | Data for `dk_major`, `dk_grants`, `sdu`, `phd_project`, `bilateral`, `eu` and `international` |
| `settings.md` | Your search profile |
| `added.json` | The date when each listing first appeared |
| `build.py` | Builds the dashboard and CSV from `data/` |
| `report.py` | Compares the data with last week's snapshot and writes the report |
| `template.html` | Dashboard template |
| `SETUP.md`, `WEEKLY_SCAN.md` | Instructions for OpenCode |
| `START_HERE.html`, `QUICK_START.md` | Setup and quick-start guides |

AI agents collect data from foundations' official websites. The dashboard marks listings as *unverified* when no official source confirms them.

---

## License

GrantSeeker is available under the [MIT License](LICENSE).
