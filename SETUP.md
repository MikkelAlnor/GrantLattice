# Setup: weekly scan for research stays abroad and PhD funding

GrantLattice finds grants for PhD research stays abroad, conferences, courses and PhD projects. Each Monday, you receive updates about new listings and upcoming deadlines.

## First use (about 5 minutes)

1. Extract the ZIP archive, for example into `~/GrantLattice`.
2. Open OpenCode.
3. Click **Open project**.
4. Select the project folder.
5. Start a new session.
6. Write: "Read SETUP.md. Configure the weekly scan."
7. At the end of setup, OpenCode asks if it should run the first scan now. GrantLattice starts with no listings. The first scan collects them (about 10–20 minutes).
8. Open `dashboard.html` in your browser.

Requirements: Python 3 and an OpenCode model with web search. Current macOS versions do not always include Python. Check with `python3 --version` and install Python from [python.org](https://www.python.org/downloads/) if needed. No Python packages are required.

## What the automation does

Every Monday at **07:00 (Europe/Copenhagen)**, the session receives: "Run the weekly scan as described in WEEKLY_SCAN.md."

OpenCode:
1. Starts research agents using Haiku or Sonnet.
2. Updates `data/`.
3. Rebuilds the dashboard.
4. Sends a report to the session.
5. Saves the report in `reports/`.

The computer and OpenCode must be on. A missed scan runs when OpenCode next starts.

## Change the search

Write your changes in the session. Examples:
- "I will visit Japan for 3 months in spring 2027."
- "Exclude PhD scholarships. I am already employed."
- "Notify me 60 days before each deadline."

OpenCode updates the active settings file. If `settings.local.md` exists, it is used
for the private profile; otherwise `settings.md` is used. The local file is
ignored by Git. The changes apply from the next scan. You can see the current
settings in the active file and at the top of `dashboard.html`.

## Instructions for the OpenCode agent: configure the scan

1. Run `python3 validate.py` in the project folder. A new installation prints "No listings yet". This is normal. If it reports errors, fix the data before continuing.
2. Run `python3 build.py`. With no listings, the dashboard shows "No listings yet" and the command for the first scan.
3. List the automations first, e.g. with `automation.list`. If "Weekly scan – GrantLattice" already exists, do not create another one; otherwise create it with `automation.create` in Code Mode:
   The cron and time zone follow the Schedule section of the active settings file.
   ```js
   await tools.automation.create({
     name: "Weekly scan – GrantLattice",
     trigger: { type: "cron", cron: "0 7 * * 1", tz: "Europe/Copenhagen" },
     action: {
       type: "prompt",
       prompt: "Run the weekly scan as described in WEEKLY_SCAN.md in the project folder. Reply with the report."
     }
   })
   ```
   The automation sends its prompt to the session that creates it. The user must keep this session.
4. Ask about the search profile. Use the question tool if available. Keep the questions short. Let the user skip them to keep the defaults in the active settings file.
   - What is your research field and university or faculty?
   - Where and when do you plan to travel? How long will you stay? "Not known yet" is an acceptable answer.
   - Which grant types are relevant: research stays abroad, conferences/travel, courses/summer schools, PhD scholarships or project costs?
   - Are you enrolled in a PhD program, or are you seeking a PhD scholarship?
   - Should the search scope be narrow, normal or broad?
5. If `settings.local.md` does not exist, copy `settings.md` to `settings.local.md`. Update `settings.local.md` with the answers. This file contains private, user-specific preferences; do not upload or commit it.
6. Run `python3 build.py` again, so the dashboard header and profile show the new settings.
7. Ask if the user wants to run the first scan now. Use the question tool if available. If `data/` already has listings (setup runs again), offer the scan as optional instead.
   - Question: "GrantLattice has no listings yet. Run the first scan now? It takes about 10–20 minutes. If you say no, the dashboard stays empty until the first scheduled scan on <date and time of the next scan>."
   - Options: "Yes, run the first scan now (recommended)" and "No, wait for the scheduled scan".
   - If yes: first finish step 8, then run the scan as described in WEEKLY_SCAN.md. When it is done, tell the user to open or reload `dashboard.html`.
   - If no: tell the user that they can start the scan at any time with: "Run the weekly scan as described in WEEKLY_SCAN.md."
8. Confirm the search profile and the next scan time. Explain that the user can pause, change or delete the automation through the session. They can also change the search there.

## Instructions for the OpenCode agent: change the search

The user can change the search at any time. Examples:
- "I will visit the USA in autumn 2027."
- "Include only conferences and courses."
- "Exclude internal SDU funds."
- "Always include the Knud Højgaard Foundation."
- "Notify me 60 days before each deadline."
- "Search more broadly."

1. If `settings.local.md` does not exist, copy `settings.md` to `settings.local.md`.
2. Update the relevant lines in `settings.local.md` and its *Last changed* date. Keep user-specific settings in this ignored file. Do not change the generic `settings.md`, `WEEKLY_SCAN.md` or the agent instructions.
3. Show a short before-and-after summary.
4. Explain that the changes apply from the next scan. Offer to run the scan now.
5. For display-only changes, direct the user to the filters in `dashboard.html`. They can filter by country or category without changing the search.
6. To change the scan time, find the automation ID with `automation.list`.
7. Update the schedule with `automation.update`.

The scripts read the notification threshold from **Notice (days)** in the active settings file.
