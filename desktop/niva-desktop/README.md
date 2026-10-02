# NIVA Desktop

NIVA stays available from the macOS menu bar when its window is closed. Use `Command+Shift+Space` to show it again, or choose **Quit NIVA** from the menu-bar icon to stop the assistant and its local backend.

The renderer can request microphone and camera access through Electron. Voice wake listening remains active while the window is hidden when enabled. Camera awareness is opt-in and uses local vision only; raw frames are not retained.

NIVA is desktop-first and offline-first. Electron loads the bundled local UI directly and starts the local Python backend when needed. Port 3000 and a browser window are not required.

## Run

```bash
cd desktop/niva-desktop
npm install
npm start
```

`npm start` builds the local renderer and opens NIVA. During UI development, build once and launch without rebuilding:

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

Next desktop work should add native tray controls, global shortcut capture, deeper screen/window context capture, richer permission center UI, and a signed macOS build pipeline.
