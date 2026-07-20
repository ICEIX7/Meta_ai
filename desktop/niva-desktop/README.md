# NIVA Desktop

Electron shell for running the NIVA dashboard as a desktop app while the local backend and web frontend keep their current ports.

## Run

```bash
cd desktop/niva-desktop
npm install
NIVA_DASHBOARD_URL=http://localhost:3000 npm run dev
```

Start the backend and frontend first:

```bash
cd backend
uv run uvicorn app.main:app --reload
```

```bash
cd frontend
npm run dev -- --port 3000
```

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
- Keeps real desktop control inside the backend permission layer.

Next desktop work should add native tray controls, global shortcut capture, deeper screen/window context capture, richer permission center UI, and a signed macOS build pipeline.
