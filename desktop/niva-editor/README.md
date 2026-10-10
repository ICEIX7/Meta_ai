# NIVA Editor Bridge

Shares the active editor with local NIVA only after you run **NIVA: Share Current Editor** and approve the prompt. Pair using **NIVA: Pair From Token File** and select the private `backend/data/editor-token` file. NIVA Desktop supplies its actual local port in the adjacent connection descriptor. Manual token pairing is also available. Select the same project in NIVA first.

Shared context expires after two minutes or after twelve seconds without a heartbeat. Sharing with a cloud model requires a separate per-command confirmation in NIVA. Document changes, closing files, changing selections and editor switches invalidate the snapshot. Language providers supply references, definitions, symbols, type hovers and diagnostics when supported. Re-share after reconnecting; old snapshots are not revived automatically.

Requires trusted local workspaces. Backend endpoint defaults to `http://127.0.0.1:8000`; only loopback HTTP endpoints are allowed. Never use an API key as the pairing token. Do not share secret files.

Package locally on macOS with `node package-extension.js`; install the resulting VSIX from VS Code's Extensions menu. No marketplace upload is performed.
