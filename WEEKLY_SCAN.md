# Weekly scan: instructions for OpenCode

OpenCode reads this file when the automation runs. The *Schedule* section of the active settings file sets the day and time. You coordinate the research agents. Find grants for PhD research stays abroad, conferences, courses and PhD projects.

## Steps

1. **Read the active settings file.** Read `settings.local.md` if it exists;
   otherwise read `settings.md`. The local file is private and ignored by Git.
   The active profile decides what to search for and what to keep. Exception: keep listings of every grant type. The dashboard and report hide the grant types that the profile excludes, so the user can show them again without a new scan.
   - For a foundation group set to "no", do not start an agent. Leave that group's `data/<file>.json` unchanged.
   - **First scan:** if `data/` has no listings (`python3 validate.py` prints "No listings yet"), each agent builds its file from scratch. The file may not exist yet. Use the **normal** scope, even if the profile says narrow. Tell the user that the first scan takes about 10–20 minutes.
   - Include these sections in every subagent's instructions under **USER SETTINGS**: *Profile*, *What to include*, *Foundations to always include*, and *Foundations to exclude*.
   - If *Planned stay* contains a destination and dates, prioritize matching programs. State in `deadline_note` whether the applicant can meet the deadline before departure.
   - **narrow:** Update existing listings. Add listings only from foundations already in the file.
   - **normal:** Use the scope below.
   - **broad:** Also search actively for new grants that match the profile. Use web search, for example through Legatbogen.dk.
2. **Find models.** Use the OpenCode models tool to find available models. Select the cheapest Haiku model for `dk_major`, `dk_grants`, `sdu`, `phd_project` and `bilateral`. Select a Sonnet model for `eu` and `international`. If unavailable, use the cheapest model that supports webfetch and websearch.
3. **Run `python3 validate.py --backup`.** This saves a copy of `data/` in `state/previous/data/`, so you can check and restore the data after the scan.
   Then **start parallel subagents** of type `general`, one for each active group below. Give each agent the shared instructions, its scope and the user settings. Replace `FILE` with the absolute path to its `data/<file>.json`.
4. **Wait for all agents to finish.** If an agent reports many unverified listings, send one follow-up request to check them with web search.
5. **Run `python3 validate.py`.** If it reports errors, fix the listed records in `data/` and run it again. If it reports a duplicate program, such as EMBO or FEBS in both `eu` and `international`, remove the duplicate and keep the most complete listing. If it warns that a group shrank a lot, check that the agent did not drop listings by mistake. Restore them from `state/previous/data/` if needed.
   Then **run `python3 check_links.py`.** For each broken link, find the current official page with web search and update `link`. If no official page exists, link to the closest official overview page and say so in `deadline_note`. List links marked "check by hand" in your reply.
6. **Run `python3 report.py`.**
7. **Run `python3 build.py`.** The report identifies new and changed listings for the dashboard.
8. **Reply to the user.** Start with one line about the active search profile. Include the new report from `reports/`: approaching deadlines, new, changed and removed listings, and removed deadlines. State that `dashboard.html` is updated. Keep the reply short. Do not send data outside the machine through email or GitHub.

## Shared instructions for each subagent

You are a research agent. Today's date: [TODAY].

Update `FILE` with grants for PhD students at Danish universities. Include:
- Research stays or exchanges abroad.
- Conferences and travel.
- Courses and summer schools.
- PhD scholarships and project costs.

The default fields are biochemistry, molecular biology, biomedicine and general natural sciences. Include grants open to all fields.

Follow **USER SETTINGS** below. They override the default scope. Remove listings with an excluded destination, research field or foundation, and grants below the minimum amount. Do not remove listings because of their grant type: keep all grant types, because the dashboard and report hide excluded types. Always include the required foundations that belong to your group. Include only programs that PhD students can apply for, not programs limited to postdoctoral researchers or principal investigators.

Read the existing file first, if it exists. On the first scan it is missing or empty: build the list from scratch. Check each foundation's official website. Update the deadline, amount and link. Add relevant new listings. Remove discontinued programs and programs that exclude PhD students. Keep `foundation` and `program` unchanged for existing listings. These fields identify new listings.

Use webfetch and websearch. Never invent deadlines or amounts. If the next deadline is unpublished, use `"deadline": null`. Explain this in `deadline_note`. Label dates inferred from an annual schedule as "inferred". Set `deadline_type` as described below. Only use schedules that the official source states. Record membership requirements in `eligibility`.

Write all text in English. Use short sentences and consistent terms. Preserve official links, personal names, amounts, dates and uncertainty. Use English names for institutions and programs. Do not translate URL paths.

Each item uses this schema:

```json
{
  "foundation": "Foundation name",
  "program": "Program name",
  "category": "Research stay abroad",
  "deadline": null,
  "deadline_type": "fixed",
  "recurrence": ["02-01", "05-01", "08-01", "11-01"],
  "lead_time_days": 60,
  "deadline_note": "Deadline information",
  "amount_text": "Funding information",
  "amount_max_dkk": null,
  "duration": "Duration",
  "destination": "Countries or regions, such as worldwide or USA",
  "eligibility": "Applicant and membership requirements",
  "research_field": "Research fields",
  "description": "Program description",
  "link": "https://example.org/",
  "source_verified": false
}
```

Allowed categories: `Research stay abroad`, `Conference/travel`, `Course/summer school`, `PhD scholarship`, `Project costs`, `Other`.

Use a `YYYY-MM-DD` string or `null` for `deadline`.

`deadline_type`, `recurrence` and `lead_time_days` are optional. Use only the ones that apply, and delete the others from the record (the example above shows all three only to show the format):
- `"fixed"`: one dated call. Set `deadline`.
- `"recurring"`: the same dates every year. Give `recurrence` as a list of `MM-DD` strings, such as `["02-01", "05-01"]`. If the official page states the next date, also set `deadline`. The dashboard calculates the next date from `recurrence`.
- `"rolling"`: apply at any time, relative to the trip or event. Set `deadline` to `null`. Give `lead_time_days` as a whole number, such as 60 for "at least 60 days before the stay". Keep the rule in `deadline_note`.
- `"per-event"`: each event or conference has its own deadline. Set `deadline` to `null`.
If the source does not state a schedule, leave out `deadline_type`. Never guess a schedule. Use a number or `null` for `amount_max_dkk`. Use `true` or `false` for `source_verified`.

Convert amounts to DKK with these rates: EUR × 7.46, USD × 6.9, GBP × 8.6, CHF × 7.9 and JPY × 0.046. Keep these numbers in sync with RATES in build.py.

Write the complete array to `FILE`. Return a short summary of listing counts, new listings, changed deadlines and problems.

## Foundation groups

| File | Model | Scope |
|---|---|---|
| `dk_major` | Haiku | Major Danish private foundations supporting PhD travel and stays. Include Knud Højgaard, William Demant/Oticon, Hede Nielsen, Brorson, Viet-Jacobsen, Frimodt, Julie von Müllen, Ib Henriksen, Otto Mønsted, Louis-Hansen and Dagmar Marshall. |
| `dk_grants` | Haiku | Smaller Danish grants and professional societies. Include DSBMB, the Danish Chemical Society, the Danish Pasteur Society, Fiedler, Frænkel, Niels Bohr, Zonta, Foght, Erichsen and DANEMO. Find new grants through Legatbogen.dk. |
| `sdu` | Haiku | Internal funds of the university in "University / faculty" in the active settings file. Default (SDU): internal and local SDU funds. Include the Science and Health Sciences graduate schools, research stays, travel funds and course grants. Include departmental funds such as BMB/Fuhrmann, Erasmus+ through SDU, OUH and the Region of Southern Denmark PhD fund. For another university, search its graduate school, faculty and departmental funds instead. |
| `phd_project` | Haiku | PhD scholarships and project costs. Include BIF PhD Fellowships, DDSA, DDEA, Innovation Fund Denmark Industrial Researcher, the Region of Southern Denmark and Lundbeck/NAD. Include disease research charities such as the Danish Cancer Society, Danish Rheumatism Association, Danish Diabetes Association and Danish Multiple Sclerosis Society. |
| `bilateral` | Haiku | Country-specific programs. Include Fulbright Denmark, ASF, DAAD, JSPS, Sasakawa, Swiss Government Excellence Scholarships, Mitacs, the Sweden-Denmark Cultural Foundation, Nordplus, Anglo-Danish Society and Sino-Danish Center. |
| `eu` | Sonnet | Erasmus+ PhD mobility, COST STSM and Training Schools, EMBO exchange grants and courses, EMBL courses, FEBS fellowships and bursaries. Include FEMS research/training and meeting grants, Instruct-ERIC, EBSA and IUBMB. |
| `international` | Sonnet | BIF Travel Grants, Company of Biologists, Biochemical Society, Protein Society, Keystone, Cold Spring Harbor and Gordon Research Conferences. Include ASM, Biophysical Society, IUCr, RMS, Wellcome Connecting Science and SEB. Exclude EMBO and FEBS, which belong in `eu`. |

## Listing history

`state/added.json` stores the date when each listing first appeared. The dashboard shows this as **Added**. `build.py` maintains the file automatically. Do not delete or reset it.
