# NIVA Desktop

NIVA stays available from the macOS menu bar when its window is closed. Use `Command+Shift+Space` to show it again, or choose **Quit NIVA** from the menu-bar icon to stop the assistant and its local backend.

The renderer can request microphone and camera access through Electron. Voice wake listening remains active while the window is hidden when enabled. Camera awareness is opt-in and uses local vision only; raw frames are not retained.

NIVA is desktop-first and offline-first. Electron loads the bundled local UI directly and starts the local Python backend when needed. Port 3000 and a browser window are not required.

## Run

```bash
cd desktop/niva-desktop
npm install
npm run prepare:desktop
npm start
```

`npm start` opens the prepared UI without rebuilding. After UI source updates rebuild explicitly:

```bash
npm run build:ui
npm run dev
```

The desktop process checks `http://127.0.0.1:8000/health` and starts the backend with `uv` if it is not already running. Ollama must be installed with at least one local model for fully offline chat.

## Current Scope

- Opens the NIVA dashboard in a native desktop window.
- Uses context isolation and no Node integration in the renderer.
- Exposes a safe `window.nivaDesktop` bridge:
  - `backendUrl()`
  - `pingBackend()`
  - `modelHealth()`
  - `desktopState()`
  - `getModels()`
  - `selectModel({ provider, model })`
  - `selectProfile({ profile })`
  - `pickFiles()`
  - `pickImages()`
  - `pickFolder()`
  - `runCommand({ command, checkpoint, context })`
  - `listApprovals()`
  - `decideApproval({ id, approved })`
  - `openExternal(url)`
  - `speak({ text, rate, interrupt })`
  - `batteryStatus()`
  - `listReminders()` / `createReminder({ message, dueAt })` / `cancelReminder(id)`
  - `reportPresence(present)`
- Polls macOS battery state and announces low-power thresholds without repeating the same alert.
- Persists reminders under Electron's per-user application data directory and fires them while the window is hidden.
- Uses camera-presence signals only when Camera Awareness is explicitly enabled, with a two-minute absence threshold and greeting cooldown.
- Keeps real desktop control inside the backend permission layer.

## Local macOS App Build

Run `npm run package:mac` on a Mac. The resulting app and latest-build.json are in dist/. It has a verified ad-hoc signature for local use, not an Apple Developer signature or notarization. Do not describe it as a public release installer.

Only backend source, lockfile, prepared frontend, desktop modules and the local VAD model are bundled. Owner .env, tokens and databases are excluded. Packaged startup stages backend code under NIVA's application-data/runtime/backend directory and preserves that directory's existing .env/data. It needs uv and Python dependencies on first launch; local inference also needs Ollama/models. A fresh packaged runtime defaults to local Ollama rather than copying cloud secrets.

Errors starting uv/backend are recorded in backend-startup.log under NIVA application data and reported through backend status. The backend callback and API token belong to that runtime, not to another source checkout. Native microphone/camera/browser permission acceptance and Apple release signing remain separate manual checks.

As of v57, Excel/CSV prepared plans and background-job recovery summaries use
userData/state, shared across packaged versions. Recovered interrupted jobs are
not replayed. The Workflow toolbar prepares mapped data only; target-specific
fill/submit adapters are still required. See ../../docs/automation-preparation.md.
