# Setup: weekly scan for research stays abroad and PhD funding

GrantLattice finds grants for PhD research stays abroad, conferences, courses and PhD projects. Every week (by default Monday at 07:00), you receive updates about new listings and upcoming deadlines.

## First use (about 5 minutes)

1. Extract the ZIP archive, for example into `~/GrantLattice`.
2. Open OpenCode.
3. Click **Open project**.
4. Select the project folder.
5. Start a new session.
6. Write: "Read SETUP.md. Configure the weekly scan."
7. At the end of setup, OpenCode asks if it should run the first scan now. GrantLattice starts with no listings. The first scan collects them (about 10–20 minutes).
8. Open `dashboard.html` in your browser.

Requirements: Python 3.8 or newer and an OpenCode model with web search. Current macOS versions do not always include Python. Check with `python3 --version` and install Python from [python.org](https://www.python.org/downloads/) if needed. No Python packages are required.

## What the automation does

Every week, the session receives the prompt below. By default this is Monday at **07:00 (Europe/Copenhagen)**. The Schedule section of the settings sets the day, time and time zone. The prompt is: "Run the weekly scan as described in WEEKLY_SCAN.md."

OpenCode:
1. Starts research agents using Haiku or Sonnet.
2. Updates `data/`.
3. Rebuilds the dashboard.
4. Sends a report to the session.
5. Saves the report in `reports/`.

The computer and OpenCode must be on. A missed scan runs when OpenCode next starts.

**Cost:** The scan runs 7 research agents in parallel: 5 on a small model (such as Claude Haiku) and 2 on a mid-size model (such as Claude Sonnet). A real scan used about 1.8 million cached input tokens, 0.3 million cache-write tokens and 30,000 output tokens for the 7 agents. The coordinating session adds more. With pay-as-you-go API pricing, a weekly scan costs roughly USD 1–3. It costs more if the coordinating session uses a large model. The first scan can cost more, because it builds every list from scratch. With a subscription plan, the scan counts toward the usage limits of the plan. These numbers are estimates. The usage page of the provider shows the real cost.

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

The project ships `opencode.json`. It pre-approves what the weekly scan needs: the GrantLattice scripts, web pages and web search, subagents, and edits to `data/` and `settings.local.md`. So the scan can run unattended. OpenCode loads it when it opens the project and reloads it when the file changes. If OpenCode still asks for permission during setup, tell the user to click Allow. This can happen if the user's own global OpenCode settings are stricter.

1. Run `python3 validate.py` in the project folder. A new installation prints "No listings yet". This is normal. If it reports errors, fix the data before continuing.
2. Run `python3 build.py`. With no listings, the dashboard shows "No listings yet" and the command for the first scan.
3. Ask about the search profile. Use the question tool if available. Keep the questions short. Let the user skip them to keep the defaults in the active settings file.
   - What is your research field and university or faculty?
   - Where and when do you plan to travel? How long will you stay? "Not known yet" is an acceptable answer.
   - Which grant types are relevant: research stays abroad, conferences/travel, courses/summer schools, PhD scholarships or project costs?
   - Are you enrolled in a PhD program, or are you seeking a PhD scholarship?
   - Should the search scope be narrow, normal or broad?
   - Optional: On which day and at what time should the weekly scan run? The default is Monday at 07:00 in your time zone.
4. If `settings.local.md` does not exist, copy `settings.md` to `settings.local.md`. Write the answers into `settings.local.md`, and update its *Last changed* date. This file contains private, user-specific preferences; do not upload or commit it. Map the answers to the settings lines like this:

   | Answer | Settings line |
   | --- | --- |
   | Research field | **Research fields** |
   | University or faculty | **University / faculty** |
   | Planned stay | **Planned stay**. Format: `<country or city>, <start month year>–<end month year>`, or `(not specified)`. |
   | Destinations | **Destinations**. Use a comma-separated list of countries or regions, for example `Germany, Europe`. Use `worldwide` alone for no restriction. Never combine `worldwide` with countries, because `worldwide` turns the destination filter off. |
   | Grant types | **Grant types**. Remove the types the user does not want. Example: no PhD scholarships, so remove `PhD scholarship`. |
   | Enrolled or seeking | **PhD status** |
   | Minimum amount | **Minimum amount**. Use `none` or a value such as `DKK 10,000`. |
   | Search scope | **Search scope** (`narrow`, `normal` or `broad`) |
   | Scan day, time and time zone | **Scan day**, **Scan time** (HH:MM) and **Time zone** in the Schedule section. Use the user's time zone if the user gave none. |

   Rules for users outside SDU:
   - If the user's university is not SDU, keep the `sdu` group on. It then covers the internal funds of the user's own university (see WEEKLY_SCAN.md). Keep **Internal university funds** at `yes` unless the user says no.
   - The `dk_major` and `dk_grants` groups hold Danish foundations. If the user's university is outside Denmark, tell the user that these groups may not apply. The user can switch them off.
5. Run `python3 build.py` again, so the search profile in the dashboard shows the new settings.
6. Create the automation. List the automations first, e.g. with `automation.list`. If "Weekly scan – GrantLattice" already exists, do not create another one. Update it with `automation.update` if its schedule differs from the settings. Otherwise create it with `automation.create` in Code Mode.
   Build the cron from the Schedule section of the active settings file:
   - Minute and hour come from **Scan time** (HH:MM).
   - Day of week comes from **Scan day** (Sunday=0, Monday=1, … Saturday=6).
   - `tz` comes from **Time zone**.
   - Example: Monday 07:00 gives `0 7 * * 1`.

   This example uses the default schedule (Monday 07:00, Europe/Copenhagen):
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
7. Confirm the search profile and the next scan time. The next scan time is the next occurrence of **Scan day** at **Scan time** in **Time zone**, after now. Explain that the user can pause, change or delete the automation through the session. They can also change the search there.
8. Ask if the user wants to run the first scan now. Use the question tool if available. If `data/` already has listings (setup runs again), offer the scan as optional instead.
   - Question: "GrantLattice has no listings yet. Run the first scan now? It takes about 10–20 minutes. If you say no, the dashboard stays empty until the first scheduled scan on <next scan time from step 7>."
   - Options: "Yes, run the first scan now (recommended)" and "No, wait for the scheduled scan".
   - If yes: run the scan as described in WEEKLY_SCAN.md. When it is done, tell the user to open or reload `dashboard.html`.
   - If no: tell the user that they can start the scan at any time with: "Run the weekly scan as described in WEEKLY_SCAN.md."

## Instructions for the OpenCode agent: change the search

The user can change the search at any time. Examples:
- "I will visit the USA in autumn 2027."
- "Include only conferences and courses."
- "Exclude internal university funds."
- "Run the scan on Fridays at 08:00."
- "Always include the Knud Højgaard Foundation."
- "Notify me 60 days before each deadline."
- "Search more broadly."

1. If `settings.local.md` does not exist, copy `settings.md` to `settings.local.md`.
2. Update the relevant lines in `settings.local.md` and its *Last changed* date. Keep user-specific settings in this ignored file. Do not change the generic `settings.md`, `WEEKLY_SCAN.md` or the agent instructions.
3. Show a short before-and-after summary.
4. Explain that the changes apply from the next scan. Offer to run the scan now.
5. For display-only changes, direct the user to the filters in `dashboard.html`. They can filter by country or category without changing the search.
6. If the Schedule section changes (**Scan day**, **Scan time** or **Time zone**), find the automation ID with `automation.list`. Then update the automation with `automation.update`. Build the cron as in the setup steps above.

The scripts read the notification threshold from **Notice (days)** in the active settings file.

## Instructions for the OpenCode agent: update GrantLattice

Use these steps when the user says "Update GrantLattice." Never delete the user's files. Do not run `git clean`, `git reset --hard` or `rm -r` on user data.

1. Find the project folder (the folder with `SETUP.md`). Check if it is a Git clone: `git rev-parse --is-inside-work-tree`.
2. Back up the user's files. Create a new folder outside the project, such as `~/GrantLattice-backup-YYYY-MM-DD`. Copy these items into it, if they exist: `data/`, `state/`, `settings.local.md`, `reports/`, `added.json`. Also copy `grants.csv` and `dashboard.html`. Use `cp -R`. Do not use `mv`.
3. Show the user what you backed up: the backup path, and the list of files and their sizes. Count the listings in `data/*.json`. Continue only when the backup has every file that the project folder had.
4. Get the new version.
   - **Git clone:** run `git status --short`. If it lists tracked files in `data/` or `added.json`, they are older tracked copies from 1.0.0 or 1.0.1. The backup holds them, so run `git restore data added.json` for those paths only. If other tracked files have changes that the user did not mention, stop and ask. Then run `git pull`. Version 1.0.2 does not track `data/*.json` and `added.json`, so the pull removes the old tracked copies. This is expected.
   - **ZIP:** tell the user to download `GrantLattice.zip` from the [latest release](https://github.com/MikkelAlnor/GrantLattice/releases/latest) and unzip it into a **new** folder. Do not unzip over the old folder. Ask for the path of the new folder, and do the next steps there.
5. Copy the user files back from the backup into the project folder: `data/`, `state/`, `settings.local.md` and `reports/`. If the backup has `added.json` and `state/added.json` is missing, copy `added.json` into `state/`. Do not overwrite a newer file without asking. If `data/` in the project folder already has files, ask first.
6. Run `python3 validate.py`. Fix errors in the data before you continue. Then run `python3 build.py`. Tell the user to reload `dashboard.html`.
7. Check the automation. List the automations (`automation.list`). Find "Weekly scan – GrantLattice". It must belong to a session in the project folder that the user uses now. If the user moved to a new folder (ZIP update), the old automation points at the old folder. Create the automation again in the new folder as in the setup steps above, and ask the user if the old one should be paused or deleted. Do not delete it without asking.
8. Tell the user which version is installed (the `VERSION` file and the dashboard footer), where the backup is, and that they can delete the backup when everything works. Mention `CHANGELOG.md`.
