# NIVA Desktop Renderer

Static Next.js interface bundled by the NIVA Electron app. It connects directly to the local AI-OS backend and opens without login or signup.

## Interface

The renderer is intentionally a single focused conversation surface:

- Chat history and named conversation switching
- Prompt composer with attachments
- Always-listening voice input and spoken replies
- Optional local camera awareness
- One backend-managed model route with no provider picker in the UI

Planning, model fallback, tools, memory, checkpoints, and permissions continue to run behind the conversation instead of occupying dashboard pages.

## Run

Run the backend first:

```bash
cd ../backend
uv run uvicorn app.main:app --reload
```

For normal use, launch the desktop app:

```bash
cd ../desktop/niva-desktop
npm start
```

The renderer is exported to `frontend/out` and loaded directly by Electron. No browser tab or port 3000 is required.

For interface development only, `npm run dev` still starts a temporary preview on port 3000.

Default backend URL:

```text
http://127.0.0.1:8000
```

Override it with:

```text
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:8000
```
