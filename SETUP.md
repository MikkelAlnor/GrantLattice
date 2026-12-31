# Setup: weekly scan for research stays abroad and PhD funding

GrantLattice finds grants for PhD research stays abroad, conferences, courses and PhD projects. Every week (by default Monday at 07:00), you receive updates about new listings and upcoming deadlines.

## First use (about 5 minutes)

1. Extract the ZIP archive into your home folder, so that you get `~/GrantLattice`. Do not use a folder that OneDrive or iCloud syncs, such as Documents or Desktop when sync is on. Synced folders can lock files or keep them only online.
2. Open OpenCode.
3. Click **Open project**.
4. Select the project folder: the folder that contains `SETUP.md`.
5. Start a new session.
6. Write: "Read SETUP.md. Configure the weekly scan."
7. At the end of setup, OpenCode asks if it should run the first scan now. GrantLattice starts with no listings. The first scan collects them (about 10–20 minutes).
8. Open `dashboard.html` in your browser.

Requirements: OpenCode 2 or newer, Python 3.9 or newer and an OpenCode model with web search. OpenCode 1 cannot load `opencode.json`. Current macOS versions do not always include Python. Check with `python3 --version` and install Python from [python.org](https://www.python.org/downloads/) if needed. If you installed Python just now, restart OpenCode. No Python packages are required. On Windows, use `py` or `python` instead of `python3`, and right-click the ZIP archive and choose **Extract All** (a double-click only shows its content). In the Extract All window, remove the last `\GrantLattice` from the path. Otherwise, Windows puts a folder `GrantLattice` inside another folder `GrantLattice`. In that case, open the inner folder in OpenCode: the folder that contains `SETUP.md`. A path such as `~/GrantLattice` means `C:\Users\<name>\GrantLattice`.

## What the automation does

Every week, the session receives the prompt below. By default this is Monday at **07:00 (Europe/Copenhagen)**. The Schedule section of the settings sets the day, time and time zone. The prompt is: "Run the weekly scan as described in WEEKLY_SCAN.md in the project folder. Reply with the report."

OpenCode:
1. Starts research agents on a small and a mid-size model from your AI provider, for example Claude Haiku and Sonnet, or Gemini Flash and Pro. One agent per foundation group checks the known foundations. One more agent looks for new foundations that match the profile.
2. Updates `data/`.
3. Rebuilds the dashboard.
4. Sends a report to the session.
5. Saves the report in `reports/`.

The computer and OpenCode must be on, and the computer must be online. A missed scan runs when OpenCode next starts. Choose a scan time when the computer is usually on.

If the computer sleeps at the scan time, OpenCode can start the scan during a short wake without internet. The scan then stops at once with "API Error: Can't reach the API server" (ENOTFOUND). A second automation, "Retry weekly scan – GrantLattice", runs `retry_scan.py` every 30 minutes from 08:00 to 21:30. After such a failure, it starts the weekly scan again when the computer is online. It does this at most 2 times a week, and only for a scan that failed because of the network. It uses no AI model, so it costs nothing. It needs the `opencode` command. If the command is missing, setup skips the retry automation.

The automations belong to the session that creates them. If you lose this session, or if you move to a new computer or folder, open the project folder in OpenCode, start a new session and write: "Repair the weekly scan."

To keep your shortlist marks, click **Save my marks** in the dashboard. Then write in the session: "Import my marks."

**Cost:** The scan runs up to 8 research agents in parallel: 5 on a small model and 3 on a mid-size model from your AI provider. If the provider has no models of these sizes, the scan uses the model of the session. A real scan with 7 agents on Claude Haiku and Sonnet, before the search for new foundations existed, used about 1.8 million cached input tokens, 0.3 million cache-write tokens and 30,000 output tokens. The agent that looks for new foundations adds to this. The coordinating session adds more. With pay-as-you-go API pricing, a weekly scan with these models costs roughly USD 1–3. It costs more if the coordinating session uses a large model. Other providers and models can cost more or less. The first scan can cost more, because it builds every list from scratch. With a subscription plan, the scan counts toward the usage limits of the plan. These numbers are estimates. The usage page of the provider shows the real cost.

## Change the search

Write your changes in the session. Examples:
- "I will visit Japan for 3 months in spring 2027."
- "Exclude PhD scholarships. I am already employed."
- "Notify me 60 days before each deadline."
- "Build a new foundation list. My goal: a 6-month stay in a structural biology lab in the USA."

OpenCode updates the active settings file. If `settings.local.md` exists, OpenCode
uses it for the private profile. If not, OpenCode uses `settings.md`. Git ignores
the local file. The changes apply from the next scan. You can see the current
settings in the active file and at the top of `dashboard.html`.

## Instructions for the OpenCode agent: configure the scan

**Check the project folder first.** `SETUP.md` must be in the root of the project folder that is open in OpenCode. If `SETUP.md` is in a subfolder, for example `GrantLattice/SETUP.md`, stop. Tell the user to open the folder that contains `SETUP.md` in OpenCode and to start a new session there. The permissions in `opencode.json` apply only when that folder is the project folder. Do not continue in the wrong folder.

The project ships `opencode.json`. It sets the permissions for this folder. OpenCode loads it when it opens the project and reloads it when the file changes.
- The first rule makes every permission check ask for approval. OpenCode allows everything by default, so this rule is necessary. Some OpenCode tools, such as the automation and model tools, make no permission check.
- Later rules allow only what the weekly scan needs: reads in the project folder, the GrantLattice scripts, edits to `data/*.json` and `settings.local.md`, and the `grant-research` agent.
- The `grant-research` agent does the web research. It can read web pages, search the web and write `data/*.json`. It cannot run commands, read `settings.local.md`, `state/` or `reports/`, or change automations.
- The main session cannot use web pages or web search. It cannot edit the scripts, `template.html`, the instructions, `opencode.json` or `.opencode/`. Redirects such as `>` are blocked in shell commands.

During setup and updates, OpenCode can ask for approval, for example before it copies files to a backup folder. Tell the user to approve only commands that the GrantLattice files describe, and to reject other requests. Tell the user not to choose "Allow always" for a command that they do not understand.

If `python3` is not found, use `py` or `python` for all commands in this file. `opencode.json` allows all three.

1. Run `python3 validate.py` in the project folder. A new installation prints "No listings yet". This is normal. If it reports errors, fix the data before continuing.
2. Run `python3 build.py`. With no listings, the dashboard shows "No listings yet" and the command for the first scan.
3. Ask about the search profile. Use the question tool if available. Keep the questions short. Let the user skip them to keep the defaults in the active settings file.
   - What is your research field and university or faculty?
   - Where and when do you plan to travel? How long will you stay? "Not known yet" is an acceptable answer.
   - Which grant types are relevant: research stays abroad, conferences/travel, courses/summer schools, PhD scholarships or project costs?
   - Are you enrolled in a PhD program, or are you seeking a PhD scholarship?
   - Which foundation list do you want? Options: "Standard list (biochemistry and natural sciences in Denmark)" and "Build a list from my goal".
     - If the user selects "Build a list from my goal", ask: "Describe your goal in 1–3 sentences. Example: I need funding for a 3-month stay in a structural biology lab in Germany in 2027."
   - Should the search scope be narrow, normal or broad?
   - Optional: On which day and at what time should the weekly scan run? The default is Monday at 07:00 in your time zone.
4. If `settings.local.md` does not exist, create it with the read and write tools: read `settings.md` and write its content to `settings.local.md`. This needs no shell command, so it works on every operating system. On macOS and Linux, `cp settings.md settings.local.md` also works. In `settings.local.md`, replace the first paragraph (it describes `settings.md`) with: "This file holds your private search profile. GrantLattice uses it instead of `settings.md`. Git ignores it." Write the answers into `settings.local.md`, and update its *Last changed* date. This file contains private, user-specific preferences. Do not upload or commit it. Map the answers to the settings lines like this:

   | Answer | Settings line |
   | --- | --- |
   | Research field | **Research fields** |
   | University or faculty | **University / faculty** |
   | Planned stay | **Planned stay**. Format: `<country or city>, <start month year>–<end month year>`, or `(not specified)`. Add the country to a city, for example `Boston, USA`. |
   | Destinations | **Destinations**. Use a comma-separated list of countries or areas in English, for example `Germany, Europe`. The scripts know the country names and these areas: Europe, Nordic countries, Scandinavia, Baltic countries, Asia, Middle East, Africa, Latin America, South America, Central America, Caribbean, North America and Oceania. Use `worldwide` alone for no restriction. Never combine `worldwide` with countries, because `worldwide` turns the destination filter off. |
   | Grant types | **Grant types**. Remove the types the user does not want. Example: no PhD scholarships, so remove `PhD scholarship`. |
   | Enrolled or seeking | **PhD status** |
   | Minimum amount | **Minimum amount**. Use `none` or a value such as `DKK 10,000`. |
   | Foundation list | **Foundation list**: `standard`, or `custom (built from your goal on YYYY-MM-DD)` |
   | Goal | **Goal**. Use the user's words. Use `(not specified)` if the user selected the standard list. |
   | Search scope | **Search scope** (`narrow`, `normal` or `broad`) |
   | Scan day, time and time zone | **Scan day**, **Scan time** (HH:MM) and **Time zone** in the Schedule section. Use the user's time zone if the user gave none. |

   Rules for users outside SDU:
   - If the user's university is not SDU, keep the `sdu` group on. It then covers the internal funds of the user's own university (see WEEKLY_SCAN.md). Keep **Internal university funds** at `yes` unless the user says no.
   - The `dk_major` and `dk_grants` groups hold Danish foundations. If the user's university is outside Denmark, tell the user that these groups may not apply. The user can switch them off.
   If the user selected "Build a list from my goal", build the list now. Follow "Instructions for the OpenCode agent: build a foundation list" below.
5. Run `python3 build.py` again, so the search profile in the dashboard shows the new settings.
6. Create the automation. List the automations first, e.g. with `automation.list`.
   - If "Weekly scan – GrantLattice" already exists but belongs to another session or another folder, follow steps 3–5 of "Instructions for the OpenCode agent: repair the weekly scan" below instead.
   - If "Weekly scan – GrantLattice" already exists in the current session, do not create another one. Update it with `automation.update` if its schedule differs from the settings. If `automation.update` is not available (OpenCode before 2.6), ask the user. Then delete the old automation with `automation.delete`, and create it again with the same name and prompt and the trigger from the settings.
   - If it does not exist, create it with `automation.create` in Code Mode.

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

   Then create the retry automation. It starts the weekly scan again after a scan failed because the computer had no internet (see "What the automation does").
   - Run `python3 retry_scan.py --dry-run`. A line that starts with "Dry run: No retry" is the normal result. If it prints "Retry check failed", tell the user the message and skip the retry automation. The weekly scan works without it.
   - If "Retry weekly scan – GrantLattice" already exists in the current session, do not create another one. If its command or `tz` differs from the example below, update it with `automation.update`.
   - If it does not exist, create it with `automation.create` in Code Mode. Use the Python command that worked for the dry run (`python3`, `py` or `python`) and `tz` from **Time zone**. If OpenCode does not accept a shell action (an older OpenCode), skip the retry automation and tell the user.

   ```js
   await tools.automation.create({
     name: "Retry weekly scan – GrantLattice",
     trigger: { type: "cron", cron: "*/30 8-21 * * *", tz: "Europe/Copenhagen" },
     action: { type: "shell", command: "python3 retry_scan.py" },
     timeout: "2 minutes"
   })
   ```
   The command runs in the project folder and uses no AI model.
7. Confirm the search profile and the next scan time. The next scan time is the next occurrence of **Scan day** at **Scan time** in **Time zone**, after now. Explain that the user can pause, change or delete the automations through the session. They can also change the search there.
8. Ask if the user wants to run the first scan now. Use the question tool if available. If `data/` already has listings (setup runs again), offer the scan as optional instead.
   - Question: "GrantLattice has no listings yet. Run the first scan now? It takes about 10–20 minutes. If you say no, the dashboard stays empty until the first scheduled scan on <next scan time from step 7>."
   - Options: "Yes, run the first scan now (recommended)" and "No, wait for the scheduled scan".
   - If yes: run the scan as described in WEEKLY_SCAN.md. When it is done, tell the user to open or reload `dashboard.html`.
   - If no: tell the user that they can start the scan at any time with: "Run the weekly scan as described in WEEKLY_SCAN.md."
9. End with a short message that setup is done. Say:
   - "Setup is done."
   - When the weekly scan runs (Scan day, Scan time and Time zone), and that the weekly report arrives in this session. Tell the user to keep this session.
   - If you created the retry automation: that it starts the scan again when the computer had no internet at the scan time.
   - That `dashboard.html` shows the listings, and its **Last scan** date shows when the last scan finished.
   - That the user can change the search at any time by writing in this session.

## Instructions for the OpenCode agent: change the search

The user can change the search at any time. Examples:
- "I will visit the USA in autumn 2027."
- "Include only conferences and courses."
- "Exclude internal university funds."
- "Run the scan on Fridays at 08:00."
- "Always include the Knud Højgaard Foundation."
- "Notify me 60 days before each deadline."
- "Search more broadly."
- "Build a new foundation list from my goal: …"
- "Use the standard foundation list."
- "Add the Carlsberg Foundation to my list."
- "Stop the search for new foundations."

1. If `settings.local.md` does not exist, create it as in setup step 4: read `settings.md` and write its content to `settings.local.md` with the write tool.
2. Update the relevant lines in `settings.local.md` and its *Last changed* date. Keep user-specific settings in this ignored file. Do not change the generic `settings.md`, `WEEKLY_SCAN.md` or the agent instructions. Then run `python3 validate.py`. If it shows a settings warning, fix the line that it names.
3. Show a short before-and-after summary.
4. Explain that the changes apply from the next scan. Offer to run the scan now.
5. Foundation lists:
   - "Build a new foundation list": update **Goal**. Then follow "Instructions for the OpenCode agent: build a foundation list" below.
   - "Use the standard foundation list": copy the group lines and their *Foundations* and *Note* lines from `settings.md` into `settings.local.md`. Keep the user's yes/no choices. Set **Foundation list** to `standard`.
   - "Add <foundation> to my list": add the name to the *Foundations* list of the group that fits best.
   - "Stop the search for new foundations": set the `discovered` group to `no`.
6. For display-only changes, direct the user to the filters in `dashboard.html`. They can filter by country or category without changing the search.
7. If the Schedule section changes (**Scan day**, **Scan time** or **Time zone**), find the automation ID with `automation.list`. Then update the automation with `automation.update`. Build the cron as in the setup steps above. If `automation.update` is not available (OpenCode before 2.6), ask the user. Then delete the old automation with `automation.delete`, and create it again with the same name and prompt and the new trigger. If **Time zone** changes, also update the `tz` of "Retry weekly scan – GrantLattice" with `automation.update`.

The scripts read the notification threshold from **Notice (days)** in the active settings file.

## Instructions for the OpenCode agent: build a foundation list

Use these steps during setup when the user selects "Build a list from my goal", and when the user asks for a new list.

1. Start one subagent of type `grant-research`. Use the mid-size model. Select it as step 3 of `WEEKLY_SCAN.md` describes. Give it:
   - the *Profile* and *What to include* sections of `settings.local.md`, including **Goal**.
   - the *Foundation groups* section of `settings.md` as an example of the format.
   - the instructions in step 2.
2. Instructions for the subagent:
   - Find foundations and programs that match the goal, the research fields, the university, the PhD status and the destinations. Use websearch. Read the official pages with the webfetch tool. In OpenCode 2.7 and later, webfetch is not a tool: use `fetch()` in the execute tool, remove the HTML tags in the script and return only the text that you need. Use `fetch()` only to read pages.
   - Keep the 7 group names: `dk_major`, `dk_grants`, `sdu`, `phd_project`, `bilateral`, `eu` and `international`. Write a new description in brackets for each group, adapted to the user's country and field:
     - `dk_major`: large private foundations in the user's country.
     - `dk_grants`: smaller grants and professional societies.
     - `sdu`: internal funds of the user's university. Keep the name `sdu` for every university.
     - `phd_project`: PhD scholarships and project costs.
     - `bilateral`: programs for stays in one specific country.
     - `eu`: European programs.
     - `international`: international societies and conferences.
   - List 3–15 foundations in each group. Add a foundation only if its official website exists and PhD students can apply. Put each foundation in one group only.
   - If a group has no relevant foundations, set it to `no` and write `Foundations: (none)`.
   - Add a *Note* line only for a search rule, such as a grant database to use.
   - Return only the group lines in the format of `settings.md`. Do not return the `discovered` line.
3. Replace the group lines in the *Foundation groups* section of `settings.local.md` with the result. Keep the `discovered` line. Set **Foundation list** to `custom (built from your goal on YYYY-MM-DD)`. Update *Last changed*.
4. Show the user a short summary: each group with its number of foundations and 3 example names.
5. Ask: "Use this foundation list?" Use the question tool if available. Options: "Yes, use this list (recommended)" and "Use the standard list instead". The user can also type changes, such as "Remove X" or "Add Y". Apply the answer.
6. The new list applies from the next scan. During setup, the first scan uses it.

## Instructions for the OpenCode agent: update GrantLattice

Use these steps when the user says "Update GrantLattice." Never delete the user's files. Do not run `git clean`, `git reset --hard` or `rm -r` on user data.

1. Find the project folder (the folder with `SETUP.md`). Check if it is a Git clone: `git rev-parse --is-inside-work-tree`.
2. Back up the user's files. Create a new folder outside the project, such as `~/GrantLattice-backup-YYYY-MM-DD`. Copy these items into it, if they exist: `data/`, `state/`, `settings.local.md`, `reports/`, `added.json`. Also copy `grants.csv` and `dashboard.html`. On macOS and Linux, use `cp -R`. On Windows, use `Copy-Item -Recurse` in PowerShell, and write `$HOME` instead of `~`, for example `$HOME\GrantLattice-backup-YYYY-MM-DD`. Do not use `mv` or `Move-Item`.
3. Show the user what you backed up: the backup path, and the list of files and their sizes. Count the listings in `data/*.json`. Continue only when the backup has every file that the project folder had.
4. Get the new version.
   - **Git clone:** update to the newest commit on `main` (`origin/main`).
     1. Run `git status --short`. If it lists tracked files in `data/` or `added.json`, they are older tracked copies from a test version (23–26 December 2026). The backup holds them, so run `git restore data added.json` for those paths only. If other files have changes that the user did not mention, stop and ask.
     2. Run `git fetch origin`.
     3. Run `git branch --show-current`. If it prints `main`, continue. If it prints nothing, the clone is on a release tag (an older guide cloned with `--branch vX.Y.Z`). Continue, and use the "no branch" command in step 6. If it prints another branch name, stop and ask the user.
     4. Run `git merge-base --is-ancestor HEAD origin/main`. If it fails (exit code 1), the installed version is not part of `main`. Stop and tell the user. Use the ZIP steps below instead.
     5. Show the user what changes. Run `git log --oneline HEAD..origin/main` and `git diff --stat HEAD origin/main`. If the log is empty, tell the user that GrantLattice is up to date and go to step 8 of this section. Tell the user the installed version (the `VERSION` file) and the version on `main` (`git show origin/main:VERSION`). Ask: "Update to the newest version of main?" Use the question tool if available. Continue only if the user says yes.
     6. On `main`: run `git merge --ff-only origin/main`. With no branch: run `git switch main`, then `git merge --ff-only origin/main`. If there is no local branch `main`, `git switch` makes it from `origin/main`. If Git refuses, stop and tell the user. Do not use `git pull`, `git reset`, `--force` or a forced checkout.
     GrantLattice does not track `data/*.json` and `added.json`, so an update from a test version removes the old tracked copies. This is expected.
   - **ZIP:** tell the user to download `GrantLattice.zip` from the [latest release](https://github.com/MikkelAlnor/GrantLattice/releases/latest). Tell the user to check the file before they unzip it. The release notes give the SHA-256 checksum of `GrantLattice.zip`. On macOS, run `shasum -a 256 GrantLattice.zip`. On Linux, run `sha256sum GrantLattice.zip`. On Windows, run `certutil -hashfile GrantLattice.zip SHA256`, or `Get-FileHash GrantLattice.zip` in PowerShell. The result must be the same as the checksum in the release notes. If it is different, do not use the file. Unzip it into a **new** folder. Do not unzip over the old folder. Ask for the path of the new folder, and do the next steps there. The new folder is the folder that contains `SETUP.md`. On Windows, Extract All can put it inside another folder `GrantLattice`.
5. Copy the user files back from the backup into the project folder: `data/`, `state/`, `settings.local.md` and `reports/`. If the backup has `added.json` and `state/added.json` is missing, copy `added.json` into `state/`. Do not overwrite a newer file without asking. If `data/` in the project folder already has files, ask first.
6. Only now run the scripts of the new version. Run `python3 validate.py`. Fix errors in the data before you continue. Then run `python3 build.py`. Tell the user to reload `dashboard.html`.
7. Check the automation.
   - **Git clone:** follow "Instructions for the OpenCode agent: repair the weekly scan" below.
   - **ZIP:** the old automations belong to a session in the old folder. This session cannot move them. Tell the user to open the new folder in OpenCode, start a new session there and write: "Repair the weekly scan." Repair then offers to pause or delete the old automations.
8. Tell the user which version is installed (the `VERSION` file and the dashboard footer), where the backup is, and that they can delete the backup when everything works. Mention `CHANGELOG.md`.

## Instructions for the OpenCode agent: repair the weekly scan

Use these steps when the user says "Repair the weekly scan." This is for a lost session, a new computer or a moved project folder. Never delete an automation without asking the user.

1. Check the project folder. `SETUP.md` must be in the root of the project folder that is open in OpenCode. If `SETUP.md` is in a subfolder, for example `GrantLattice/SETUP.md`, stop. Tell the user to open the folder that contains `SETUP.md` in OpenCode and to start a new session there. The permissions in `opencode.json` apply only when that folder is the project folder. If `SETUP.md` is in the root, read the Schedule section of the active settings file.
2. List the automations with `automation.list`. Find every automation with the name "Weekly scan – GrantLattice".
3. Check each one. It must belong to the current session, and the current session must be in the current project folder.
   - If one belongs to the current session: compare its cron and `tz` with the Schedule section. If they differ, update it with `automation.update`. Do not create a second automation. If `automation.update` is not available (OpenCode before 2.6), ask the user. Then delete the old automation with `automation.delete`, and create it again with the same name and prompt and the trigger from the Schedule section. Go to step 6.
   - If none belongs to the current session: go to step 4. This includes an automation in another session, an automation in another folder, and no automation at all.
4. Create the automation again in the current session with `automation.create` in Code Mode. Use the same name, trigger and prompt as in setup step 6. Build the cron from the Schedule section with the same rules.
5. If an old automation exists, show its schedule and its session or folder. Ask the user what to do with it. Use the question tool if available. Options: "Pause the old weekly scan (recommended)", "Delete the old weekly scan" and "Keep it". Tell the user that two active automations run two scans. Pause or delete only after the user answers.
6. Check the retry automation in the same way. Find every automation with the name "Retry weekly scan – GrantLattice". If one belongs to the current session, compare its command and `tz` with setup step 6, and update them if they differ. If none belongs to the current session, do the dry run and create it as in setup step 6. If an old one belongs to another session or folder, ask the user what to do with it, as in step 5. Options: "Pause the old retry (recommended)", "Delete the old retry" and "Keep it".
7. Confirm the next scan time as in setup step 7. Tell the user to keep this session, because the automation sends its prompt to it.
8. If `data/` has no listings (for example on a new computer), tell the user to copy `data/`, `state/`, `settings.local.md` and `reports/` from the old folder. Otherwise, offer the first scan as in setup step 8.

## Instructions for the OpenCode agent: import marks

Use these steps when the user says "Import my marks." The user first clicks **Save my marks** in the dashboard. The browser saves a file such as `grantlattice-marks.json` in the Downloads folder.

1. Run `python3 build.py --import-marks` in the project folder. It finds the newest `grantlattice-marks*.json` file in the Downloads folder and in the project folder. On Windows and Linux, it also finds a Downloads folder that the user moved or that has a local name. It merges the file into `state/marks.json`, keeps a backup in `state/marks.backup.json` and builds the dashboard.
2. Tell the user what the command printed: the file that it used and the number of marks. If the command reports a problem, tell the user the message:
   - **OpenCode is not allowed to read the Downloads folder:** give the user the steps from the message. On macOS, the user opens System Settings → Privacy & Security → Files and Folders → OpenCode → Downloads. The user can also move the file into the project folder. Then run step 1 again.
   - **No saved marks file found:** tell the user to click **Save my marks** in the dashboard first. If the browser saved the file in another folder, ask the user for the path of the file. Then run `python3 build.py --import-marks "PATH"`. Replace `PATH` with that path, and keep the quotes.
3. Tell the user to reload `dashboard.html`.

The environment variable `GRANTLATTICE_DOWNLOADS` sets a different Downloads folder for every import. The user sets it only if the Downloads folder is in an unusual place.
