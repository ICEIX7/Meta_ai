# Architecture Hardening

## Implemented

- Local API capability token, constant-time verification and explicit CORS origins. Health remains public; editor routes require either their independent token or the API token.
- Desktop injects the token only into the main renderer's exact loopback backend requests and native backend fetches. Redirects cannot forward the token.
- Web pairing accepts a local token file and stores it in sessionStorage. Extension pairing lives in its own options page; tokens stay in extension-local storage and are never returned to page content scripts.
- AI-OS text commands use ContextVar settings snapshots, including spawned tasks and read-only second review. Runtime controls outside the command continue updating defaults. Offline fallback is scoped to its command.
- Browser speech helpers moved out of ChatPanel into frontend/lib/browser-speech.ts; backend connection authentication moved out of Electron main into backend-connection.js. Large modules still need incremental extraction.
- Frontend npm test and GitHub Actions for unit/contract/client checks. Desktop start no longer rebuilds; run prepare:desktop after source updates.

## Migration

1. Restart backend and Desktop together. Health remains compatible, but older clients need pairing before accessing non-health endpoints.
2. For the standalone web dashboard select backend/data/api-token on its pairing screen. For the extension use Extension Options. Keep keys and tokens out of screenshots, prompts and commits.
3. If a token is compromised, stop backend, remove backend/data/api-token, restart backend and re-pair clients. Desktop reads the replacement automatically. NIVA_API_TOKEN overrides the file for controlled local setups.
4. For a fresh Desktop install run npm install, npm run prepare:desktop, then npm start inside desktop/niva-desktop.

## Not Complete

- This is a local single-owner security boundary, not protection against malware running as the same operating-system user. No remote-user auth, TLS termination or account isolation is claimed.
- Authenticated HTTP requests now also receive settings snapshots, except explicit model/project/reviewer control endpoints that intentionally update defaults. Direct Python callers outside HTTP/run_text still need an explicit isolated_settings scope if they mutate routing.
- Direct Canva OAuth, design reads and capability-gated generation are implemented; live owner credentials/consent and eligibility are required. Arbitrary existing-element editing and automatic access to every editor are not claimed. See canva-connection.md.
- Local macOS packaging now produces an ad-hoc-signed app and stages writable runtime data outside the bundle. It is not Apple-signed/notarized and does not bundle uv/Python dependencies/Ollama models. See desktop/niva-desktop/README.md.
- CI still needs its first hosted run. Real microphone, TTS, editor/browser integration, camera and cloud-provider checks remain separate acceptance tests.
