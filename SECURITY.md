# Security policy

## Supported versions

We fix security problems only in the latest release. Update to the latest release before you report a problem. The `VERSION` file shows your version.

## Report a vulnerability

Do not report a vulnerability in a public issue.

1. Open the repository on GitHub.
2. Click the **Security** tab.
3. Click **Report a vulnerability**.
4. Describe the problem. Give the steps to reproduce it and the version that you use.

Only you and the maintainer can read the report.

## What to expect

- We read each report and reply in the private report.
- We tell you if we accept the problem.
- We fix an accepted problem in a new release. The release note tells about the fix.
- We give you credit in the release note if you want it.

## Scope

GrantLattice runs on your computer. It has no server and it sends no data to us.

The weekly scan uses AI agents in OpenCode. The agents read web pages from foundations and other sites. These pages are untrusted. A page can contain text that tries to give instructions to the agent. This is prompt injection.

`opencode.json` limits what the agents can do without a question to you. Examples of problems in scope:

- A web page makes an agent run a command or edit a file that `opencode.json` does not allow.
- A web page makes an agent send your local files or settings to an external site.
- Data from a web page runs as code in `dashboard.html`.
- A script writes or deletes files outside the GrantLattice folder.
- A web page makes an agent create or change an automation.
- A web page makes a research agent call another tool, or OpenCode's own API, from a Code Mode script.

The research agents (`grant-research`) can search the web, read web pages, read the data files and write `data/*.json`. In OpenCode 2.7 and later, they read pages with `fetch()` in Code Mode (the `execute` tool). Each tool that a Code Mode script calls checks its own permission, and the agent denies every other tool. `opencode.json` also denies calls to OpenCode's own API (`opencode://`). The permissions cannot limit `fetch()` to reading. The instructions forbid sending data with it.

GrantLattice makes two automations in OpenCode: the weekly scan, which sends a prompt to your session, and its retry, which runs the fixed command `python3 retry_scan.py` without an AI model. Each scan checks both automations at the start.

Problems in OpenCode itself or in the AI models are out of scope. Report them to the OpenCode project or to the model provider.

## Verify a download

Each release note lists the SHA-256 checksum of `GrantLattice.zip`. Calculate the checksum of your download. Compare it with the release note. If the two values are different, do not use the file.

On macOS:

```
shasum -a 256 GrantLattice.zip
```

On Linux:

```
sha256sum GrantLattice.zip
```

On Windows:

```
certutil -hashfile GrantLattice.zip SHA256
```
