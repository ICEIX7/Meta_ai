# NIVA Editor Bridge

Shares the active editor with local NIVA only after you run **NIVA: Share Current Editor** and approve the prompt. Pair using **NIVA: Pair From Token File** and select the private `backend/data/editor-token` file. NIVA Desktop supplies its actual local port in the adjacent connection descriptor. Manual token pairing is also available.

Version 0.1.3 publishes workspace-path metadata every three seconds when this
paired extension has a focused, trusted local editor. No buffer content is sent
by this discovery heartbeat. NIVA can match it to the observed editor window and
bind the chat automatically before sharing a buffer. Startup activation does not
remove the pairing, trusted-workspace or explicit buffer-sharing requirements.

Shared context expires after two minutes or after twelve seconds without a heartbeat. Sharing with a cloud model requires a separate per-command confirmation in NIVA. Document changes, closing files, changing selections and editor switches invalidate the snapshot. Language providers supply references, definitions, symbols, type hovers and diagnostics when supported. Re-share after reconnecting; old snapshots are not revived automatically.

Requires trusted local workspaces. Backend endpoint defaults to `http://127.0.0.1:8000`; only loopback HTTP endpoints are allowed. Never use an API key as the pairing token. Do not share secret files.

Package locally on macOS with `node package-extension.js`; install the resulting VSIX from VS Code's Extensions menu. No marketplace upload is performed.
# Work Coach

Run `NIVA: Start Work Coach` in a trusted local project and confirm metadata
sharing. Pair with NIVA first to make activity available to the desktop assistant.
`NIVA: Work Status` shows the active project/file, elapsed open time, estimated
interaction time and active-file diagnostic errors. `NIVA: Stop Work Coach`
stops monitoring and revokes the current activity report.

Work reminders default to 50 minutes of observed interaction followed by an
optional 10-minute break. Unfocused windows, idle periods over five minutes and
long sleep gaps are not counted as active work. Reading without editor interaction
can be undercounted; time is not a productivity score. Timers reset on reload.

Git reminders use the built-in VS Code Git extension, if active, every 30 minutes.
Changed files prompt diff/tests/commit review. Ahead commits with an upstream
prompt review before push. This does not establish that the remote is GitHub or
up to date; NIVA does not fetch, commit or push automatically. Git may be unavailable.

Only the approved workspace is monitored. Secret filenames are excluded. No code
content or raw audio is sent by Work Coach. Backend activity expires after 30 seconds
without heartbeat; using it in model answers also requires context sharing in NIVA.
Notifications currently appear in VS Code, not as spoken desktop reminders.
This reports observed activity, not task completion or a whole-project assessment.

Break guidance: https://www.hse.gov.uk/msd/dse/work-routine.htm
