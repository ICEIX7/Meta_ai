# NIVA AI-OS

NIVA is a local AI command workspace for controlling browser tabs, desktop apps, memory, tools, files, voice, camera input, and multiple AI model providers from one product surface.

The design direction is **private local AI first**: calm green-white UI, explicit approval before risky actions, local memory, and model routing that can start with Ollama but expand to OpenAI, Gemini, Typhoon, and OpenAI-compatible gateways.

NIVA's conversation layer uses a lively female Thai persona. It mirrors the user's energy, can banter or tease gently when appropriate, stays calm for serious topics, and keeps internal model guidance out of visible chat history so conversations remain natural and continuous.

## Remodel Target

NIVA is now being shaped as a Mac-resident AI, not only a dashboard. The intended experience is: call NIVA by voice, speak naturally, let it answer with a female Thai voice, and let it operate the browser, desktop apps, music sites, files, Excel, and web references through visible approvals.

The current implementation already has the shared contract for this direction:

- deterministic intent routing before LLM calls for website opening, search, music, desktop app, image, memory, medical-reference, and spreadsheet commands
- browser actions executed by the extension because it can see and control the active page DOM
- desktop actions routed through backend/Electron permission layers
- model profiles for fast local commands, smart reasoning, pro cloud reasoning, and vision-capable routes
- local memory/chat state for preserving preferences and returning to previous conversations

See [docs/niva-remodel-blueprint.md](docs/niva-remodel-blueprint.md) for the product/runtime blueprint.

## Current Status

- **Backend:** FastAPI AI-OS service with planner, executor, tools, intent routing, memory, checkpoints, permissions, monitoring, model routing, and runtime APIs.
- **Desktop renderer:** Next.js static interface bundled inside Electron for chat, control, planning, activity, skills, memory, model settings, uploads, and voice.
- **Launch Center:** product-readiness page for setup, reliability, model capability, vision readiness, memory, approval safety, browser automation, and desktop bridge status.
- **Browser extension:** Floating popup for normal web pages. It reads active page context, accepts text/voice/upload commands, proposes web actions, and asks approval before running page automation.
- **Desktop app:** Electron shell with local API pairing, tray/background services, scoped browser targeting and a local ad-hoc-signed macOS packaging path. Public signing/notarization is not complete.
- **Canva:** direct owner OAuth, design reads and approval-gated presentation generation when the account has the required preview capability. Live account authorization remains required; arbitrary element editing is not implemented. See [Canva setup](docs/canva-connection.md).
- **Models:** Ollama, OpenAI, Gemini, Typhoon, and OpenAI-compatible providers are represented in backend settings and UI selectors.
- **Memory:** short-term chat memory plus SQLite-backed long-term memory records.
- **Vision:** upload/camera image analysis routes to Gemini/OpenAI vision when configured, or to an installed Ollama vision model such as `llava`. Text-only chat models still work for normal chat.

## Roadmap

| Phase | Status | Meaning |
| --- | --- | --- |
| Phase 1 Core Foundation | Done | planner, prompt system, models, memory, context, scheduler, variable resolver |
| Phase 2 Executor Refactor | Done | registry, metadata, validator, executor integration, tests |
| Phase 3 Tool Platform | Working layer done | browser/filesystem/terminal/desktop tool foundation and runtime registry |
| Phase 4 Agent | Working layer done | agent service, reflection, memory, self-correction foundation |
| Phase 5 Planning 2.0 | Working layer done | capability matching, cost estimation, dynamic planning foundation |
| Phase 6 Plugin System | Working layer done | manifest loader, plugin registry, plugin tools foundation |
| Phase 7 Production | Partial | streaming primitives, checkpoints, resume store, monitoring, permissions |
| Phase 8 AI-OS | Partial | multi-agent and desktop/browser orchestration foundations |
| Frontend Dashboard | Active | luxury green-white product UI, multi-page dashboard, chat history, model dropdowns |
| Browser Extension | Active | page-aware popup, voice, upload, local settings, web automation approval |
| Desktop App | Local build available | Electron shell, local auth and ad-hoc macOS bundle; production signing and device acceptance remain |

## Start (Desktop-first)

For normal use, NIVA does not need a browser dashboard or port 3000. Build the UI after installation or source changes; ordinary launches use the existing build and start the backend when needed:

```bash
cd desktop/niva-desktop
npm install
npm run prepare:desktop
npm start
```

For fully offline chat, start Ollama or keep the Ollama desktop service running. Cloud providers remain optional; when a configured cloud provider is unavailable or out of quota, NIVA automatically falls back to the configured local Ollama model.

## Local Pairing And Verification

Backend APIs require `X-NIVA-API-Token`, except health checks. On startup the backend creates `backend/data/api-token` with owner-only file permissions. Desktop attaches it only to the exact local backend origin. Editor Bridge retains its independent editor token. Never commit or share either token.

The web dashboard shows a pairing screen when required; select the local `backend/data/api-token` file. Pairing lasts only for that browser tab's session. For the browser extension, open its Extension Options and enter the API pairing token; it is stored locally in the extension, not in Chrome Sync or the visited page.

NIVA currently supports authenticated local loopback backends, not remote deployment. Run frontend tests with `npm test` in `frontend`. GitHub Actions runs backend unit/contracts, frontend lint/typecheck/tests/build, desktop and editor tests. CI does not certify real microphones, native browser automation, cloud credentials, signing, or notarization.

Each AI-OS text command owns an isolated settings snapshot. Model routing and offline fallback inside one command no longer change another concurrent command or persist as the next command's defaults. Change runtime model settings explicitly to change defaults.

See [docs/architecture-hardening.md](docs/architecture-hardening.md) for scope, migration and remaining release work.

## Development Servers

Backend:

From the repository root, run `zsh start-backend.command`. The launcher selects
the backend directory automatically. Activating the virtual environment alone
does not change the current directory.

```bash
cd backend
uv run uvicorn app.main:app --reload
```

Frontend:

```bash
cd frontend
npm run dev -- --port 3000
```

Open:

```text
http://localhost:3000
```

The development renderer calls the local backend directly. To override:

```bash
NEXT_PUBLIC_BACKEND_URL=http://127.0.0.1:8000 npm run dev -- --port 3000
```

## Model Setup

Create or edit `backend/.env`:

```env
llm_provider=typhoon
llm_profile=fast
llm_timeout_seconds=20
offline_fallback_enabled=true
offline_fallback_provider=ollama

ollama_base_url=http://127.0.0.1:11434
ollama_model=qwen3:8b
ollama_fast_model=qwen2.5:3b
ollama_smart_model=qwen3:8b
ollama_vision_model=llava

openai_api_key=
openai_model=gpt-5

gemini_api_key=
gemini_model=gemini-2.5-flash
gemini_flash_model=gemini-2.5-flash
gemini_pro_model=gemini-2.5-pro

typhoon_api_key=
typhoon_base_url=https://api.opentyphoon.ai/v1
typhoon_model=typhoon-v2.1-12b-instruct

compatible_api_key=
compatible_base_url=https://openrouter.ai/api/v1
compatible_model=openai/gpt-oss-20b
compatible_provider_name=OpenRouter

fast_provider=typhoon
smart_provider=typhoon

memory_db_path=data/niva_memory.sqlite3
```

Local Ollama example:

```bash
ollama serve
ollama pull qwen2.5:3b
ollama pull qwen3:8b
ollama pull llava
```

Use **Fast** for low-latency commands and **Smart** for harder reasoning. If Smart uses `qwen3:8b`, it can be slow on some machines. For faster local replies, keep `qwen2.5:3b` in Fast or route Smart to a cloud provider.

Image uploads use a separate vision route. If the active chat model is text-only, NIVA will automatically try Gemini/OpenAI vision first when API keys are configured, then look for an installed Ollama vision model from `ollama_vision_model` or common local vision models. This lets `qwen2.5:3b` stay fast for chat while `llava` handles actual pixel analysis.

## Provider Strategy

- **Ollama:** best for private local commands and cheap experimentation.
- **OpenAI:** best for strong general reasoning and vision when configured with a vision-capable model.
- **Gemini:** useful for fast cloud chat and multimodal/vision workflows once `gemini_api_key` is set. Start with `gemini-2.5-flash`; use the **Pro** runtime profile for `gemini-2.5-pro` when you need deeper reasoning and have enough quota.
- **Typhoon:** useful route for Thai-focused cloud model experiments.
- **Compatible:** lets NIVA use any OpenAI-style `/chat/completions` gateway such as OpenRouter, LM Studio, vLLM, llama.cpp server, Together, Groq, and similar providers.

NIVA also exposes model capabilities through `/runtime/models` and `/runtime/models/health`.
Each model now reports capabilities such as `text`, `vision`, `fast`, `reasoning`, `local`, `cloud`, `thai`, and `private`.
The AI-OS command service uses `backend/app/llm/task_router.py` to auto-route obvious tasks:

- fast profile for opening websites, desktop app commands, and explicit memory writes
- smart profile for browser analysis, vision commands, planning, and harder reasoning
- pro profile for Gemini Pro reasoning and richer multimodal work
- custom profile when the user explicitly selects a provider/model

## How Commands Flow

```mermaid
flowchart LR
    User["User text / voice / upload"] --> Surface["Web / Extension / Desktop"]
    Surface --> Intent["backend/app/intent"]
    Intent --> Router["backend/app/llm/task_router"]
    Router --> LLM["Ollama / OpenAI / Gemini / Typhoon / Compatible"]
    Intent -->|"clear command"| Action["browser / desktop / memory action"]
    Intent -->|"question or analysis"| Agent["backend/app/agent"]
    Agent --> LLM
    Action --> Approval["checkpoint + approval"]
    Approval --> Result["assistant response"]
    LLM --> Result
    Result --> Memory["short-term + SQLite long-term memory"]
```

Important behavior:

- Natural commands such as `เปิด yt`, `ช่วยเปิดเว็บ facebook ให้หน่อย`, and `เอาจี้เปิด YouTube ให้ได้ไหม` are routed before the LLM, so they become browser navigation actions instead of random search queries.
- Browser page actions such as `เข้าหน้าลงทะเบียน`, `กด Login`, and `ค้นหา ...` are first inferred in the extension from visible buttons/inputs. This still asks for approval before clicking or typing.
- Extension automation filters unsafe or vague selectors before asking for approval, so it should not blindly run positional selectors such as `nav > button:nth-of-type(1)`.
- If a command is not clearly actionable, it routes to the selected model as a normal conversation.

## Folder Guide

### `backend/`

FastAPI service and core AI-OS brain.

- `app/main.py`: creates the FastAPI app and mounts API routers.
- `app/config/settings.py`: reads `.env`; controls active provider, model profile, API keys, compatible gateway, Typhoon, and memory DB path.
- `app/api/`: local HTTP endpoints for chat, AI-OS commands, dashboard data, approvals, health, and runtime model/vision/desktop APIs.
- `app/ai_os/service.py`: main command orchestrator. It snapshots context, routes intent, handles deterministic actions, calls the agent, creates checkpoints, and returns `AIOSResult`.
- `app/intent/router.py`: command intent engine. It detects open URL, browser analysis, desktop app commands, explicit memory, and vision/file requests before the LLM.
- `app/llm/task_router.py`: capability-aware profile router. It chooses fast/smart model profiles by task type and reports model capabilities.
- `app/agent/`: agent service, reflection, correction, and summarization logic.
- `app/planner/`: plan models, parser, reasoner, dynamic planning, cost estimation, and planner service.
- `app/executor/`: executor pipeline, dispatcher, scheduler, resolver, events, and result models.
- `app/tools/`: tool registry, metadata, validators, runtime tool service, and base tool models.
- `app/memory/`: short-term chat history plus long-term tagged memory. `repository.py` now supports SQLite persistence for long-term memory.
- `app/context/`: gathers active machine/browser/terminal/vscode context.
- `app/runtime/`: model health, model switching, desktop app runtime calls, voice/camera/vision support endpoints.
- `app/approvals/`, `app/checkpoints/`, `app/permissions/`: safety layer for actions that can affect the machine or browser.
- `app/llm/`: provider factory and provider integrations for Ollama/OpenAI/Gemini/Typhoon/compatible routes.
- `app/plugins/`: plugin manifest loader and registry foundation.
- `app/product/`: product readiness service for setup wizard/reliability dashboard data.
- `app/multi_agent/`: multi-agent orchestration models and service foundation.
- `tests/`: pytest coverage for planner, executor, tools, intent, memory, runtime, providers, and APIs.

### `frontend/`

Next.js renderer source shared by the NIVA desktop app. It can still run in a browser during development, but it is no longer required as the primary product surface.

- `app/`: Next.js route shell.
- `components/dashboard/`: dashboard app shell, sidebar, chat, control center, planner, task graph, tools, memory, and settings panels.
- `components/dashboard/panels/ChatPanel.tsx`: main chat surface. Handles enter-to-send, uploads, local browser open actions, voice input, voice replies, model dropdown, checkpoint toggle, and chat history display.
- `components/dashboard/panels/ControlCenterPanel.tsx`: runtime control surface for model routes, desktop app open/close, voice command test, and camera gesture layer.
- `components/dashboard/panels/SettingsPanel.tsx`: model/provider dropdown configuration.
- `lib/`: local backend client, runtime selection, state, types, and utility functions.
- `styles/` and `app/globals.css`: NIVA green-white visual system, animations, responsive dashboard layout.

### `extension/ai-os-browser/`

Chrome/Edge extension for page-aware AI.

- `manifest.json`: extension permissions, background worker, content script, and web accessible resources.
- `src/content.js`: injects the floating NIVA popup, collects page context, handles chat, voice, uploads, camera preview, model selection, local settings, page action inference, approval cards, and action execution.
- `src/background.js`: bridge between content script and backend APIs, including settings storage, model selection, health checks, AI-OS command calls, and vision calls.
- `src/content.css`: extension UI, compact popup styling, animations, approval card styles, and responsive behavior inside the page.
- `README.md`: extension install and usage notes.

The extension is the layer that can actually click/type/scroll in a web page, because it runs inside the browser tab. The backend can plan and respond, but direct DOM actions must happen here.

### `desktop/niva-desktop/`

Electron desktop shell.

- `src/main.js`: creates the NIVA desktop window, loads the dashboard URL, exposes safe IPC handlers, and protects external navigation.
- `src/preload.js`: exposes `window.nivaDesktop` methods for backend URL, backend ping, model health, model switching, profile switching, and safe external opening.
- `README.md`: desktop app run instructions and next native-control work.

The desktop app is currently a native wrapper and bridge. Deeper desktop automation still belongs behind macOS permissions, backend approvals, and audit logs.

### `extension/ai-os-vscode/`

VS Code extension scaffold for future IDE control. It is not the main browser popup.

## Browser Extension Usage

Load unpacked extension:

```text
extension/ai-os-browser
```

Steps:

1. Open `chrome://extensions`.
2. Enable Developer mode.
3. Click **Load unpacked**.
4. Select `extension/ai-os-browser`.
5. Open a normal website and click the NIVA button.
6. Set backend URL to `http://127.0.0.1:8000` if needed.

The extension cannot run on restricted browser pages such as `chrome://`, extension stores, and some browser-owned pages.

## Voice

The Mac app now supports a persistent wake-listening mode:

- Press **Voice** once, then call **“นีว่า”** or **“Hey NIVA”** before the command. Saying the wake word by itself opens a 12-second follow-up window.
- Press **Voice** again to stop listening. NIVA suppresses recognition while her own synthesized reply is playing, so the reply does not become a new command.
- Closing the Mac window hides it instead of quitting. NIVA remains in the menu bar, keeps the local backend alive, and can be reopened with `Command+Shift+Space`.
- Choosing **Quit NIVA** from the menu bar or force-quitting ends microphone access and the backend process.

Speech recognition currently uses Chromium/macOS Web Speech support. Ollama chat and local vision can work offline, but fully offline speech-to-text is not guaranteed until a bundled local Whisper runtime is added. The current UI must not claim 100% offline voice support.

## Camera Awareness

- Say **“นีว่า เปิดกล้อง”** or use the camera button in the composer to start awareness; say **“นีว่า ปิดกล้อง”** to stop it.
- The camera samples a reduced frame every 20 seconds and asks an installed local Ollama vision model for a short activity/context description.
- Continuous awareness is local-only by design. It does not fall back to Gemini or OpenAI and does not retain raw frames.
- Only the latest text summary is kept in local storage and supplied as optional context to the next conversation. Turning camera awareness off deletes that summary.
- NIVA is instructed not to infer identity, health, emotion, or sensitive traits from camera context.

Voice input on the browser-extension surface still uses the browser Web Speech API.

- In the web dashboard and extension, press **Voice**, speak Thai or English, and NIVA auto-sends the transcript when speech recognition returns a final result.
- Voice reply can be toggled on/off. It uses browser speech synthesis and selects a natural Thai/English voice when the OS/browser provides one.
- Chrome usually works best. Some browsers expose speech-to-text only on secure origins or not at all.

## Uploads And Vision

The chat composer supports:

- image upload
- file upload
- folder upload from supported browsers

Text files are read into the command. Images are sent to the runtime vision endpoint as data URLs when size allows.

If the selected chat model is text-only, NIVA now tries to auto-route the image to a configured vision provider instead of failing immediately. It checks Gemini/OpenAI keys and installed Ollama vision models. If no vision route exists, NIVA will only know image metadata such as file name, size, width, height, and brightness.

Recommended vision routes:

- Gemini with `gemini_api_key`
- OpenAI with a vision-capable model
- Ollama with a local vision model such as LLaVA or another installed multimodal model:

```bash
ollama pull llava
```

The model health response includes `vision_ready`. If `vision_ready` is false, image uploads still work as file metadata, but not as true pixel analysis.

## Checkpoint And Approval

Checkpoint means NIVA records the planned command before/while doing work. It is useful for:

- reviewing what the AI wanted to do
- debugging failed commands
- resuming or auditing later
- keeping risky actions visible

Approval means NIVA must ask before it runs a browser or desktop action. For now, keep approval on for page clicks, typing, desktop app open/close, and future camera/gesture commands.

## Launch Center

The dashboard **Product** page calls `GET /dashboard/readiness` and turns the system state into a product checklist:

- backend API readiness
- local/cloud model setup
- vision readiness
- tool registry status
- persistent memory status
- approval gate status
- browser agent loop maturity
- desktop bridge maturity
- streaming endpoint readiness

This page is meant to replace guesswork. When something feels broken, check Product first before debugging individual panels.

## Task Graph

Task Graph exists to show how a user goal becomes smaller executable steps:

1. understand context
2. match capability/tool
3. ask approval if needed
4. execute action
5. summarize result
6. store useful memory

It is not just decoration. It is the visual debugging layer for why NIVA chose an action.

## Memory

NIVA uses two memory layers:

- **Short-term memory:** current process chat history.
- **Long-term memory:** tagged records stored in SQLite at `backend/data/niva_memory.sqlite3` by default.

Long-term memory stores explicit memories and action records such as `เปิด youtube -> open_url`.
Each record now has metadata for `account_id`, `memory_type`, `confidence`, `created_at`, and `last_used_at`.
It is still not a vector database yet. For many accounts and very large behavioral memory, add account-scoped database tables, embeddings, retention policies, encryption, and summarization. You do not need a large data center for one personal user; a local SQLite database plus occasional summaries is enough at this stage.

## Streaming

NIVA exposes two streaming endpoints:

- `POST /chat/stream` for plain chat streaming
- `POST /os/stream` for AI-OS command streaming

The current `/os/stream` implementation streams the final AI-OS response in chunks. It is ready for frontend/desktop integration and can later be upgraded to provider-native token streaming.

## Why Some Commands Still Fail

- If Ollama returns 404, the selected local model is not installed. Run `ollama pull <model>` or select an installed model.
- If Smart mode times out, the local model is too slow for the timeout or machine. Use Fast mode, increase `llm_timeout_seconds`, or route Smart to a cloud model.
- If image analysis only returns metadata, the active model is text-only or the vision provider is not configured.
- If a website does not click/register automatically, the extension may not find a visible stable button/input selector. Use a more specific command such as `กดปุ่ม Sign up` or `ค้นหา black shoes`.
- If extension voice only inserts text, the browser may have returned a partial recognition state or the page lost focus. Current code auto-submits on final result.

## Tests

Backend:

```bash
cd backend
uv run pytest
```

Focused checks used for recent changes:

```bash
cd backend
uv run pytest tests/unit/intent/test_intent_router.py tests/unit/memory/test_memory_repository.py tests/unit/memory/test_memory_service.py
```

Extension syntax:

```bash
node --check extension/ai-os-browser/src/content.js
```

Frontend:

```bash
cd frontend
npm run typecheck
npm run build
```

## Recent Implementation Notes

- Added SQLite-backed long-term memory while keeping normal `MemoryRepository()` test instances in-memory.
- Added account/type/confidence timestamps to long-term memory records.
- Added capability-aware model/task routing for fast/smart/vision workflows.
- Added model capability and `vision_ready` fields to runtime model APIs.
- Added `/os/stream` for AI-OS command streaming.
- Added desktop shell bridge for active desktop state.
- Added Product Launch Center and `/dashboard/readiness`.
- Added browser automation execution timeline after approval.
- Improved Thai/English command routing for casual website open commands.
- Added a vision intent route so attached-image questions are separated from normal chat.
- Improved extension web automation inference so clear page commands can produce approval actions before calling the LLM.
- Added direct click inference and search input inference in the extension.
- Expanded provider setup for Typhoon and OpenAI-compatible gateways.
- Improved model dropdowns across dashboard/extension/desktop bridge.
- Added voice reply toggles and speech synthesis behavior.
- Added persistent Mac wake listening, menu-bar/background lifecycle, microphone/camera permission handling, and `Command+Shift+Space` reopen shortcut.
- Added privacy-preserving local camera awareness and per-chat conversation context for more coherent voice replies.
- Added persistent reminders, macOS battery alerts, background speech events, and opt-in presence greetings.
- Added browser tab controls plus page media play, pause, mute, volume, and seek actions.
- Added a `research` tool for public-page reading/summarization and YouTube ranking by verified view count when `YOUTUBE_API_KEY` is configured.

## Awareness And Research Setup

- Reminder examples: `เตือนฉันอีก 20 นาทีให้ปิดเตา` and `เตือนให้ประชุมเวลา 14:30`.
- Battery alerts fire once at 20%, 10%, and 5% while unplugged, then reset after charging begins.
- Presence greetings require Camera Awareness to be enabled. Frames are analyzed using the configured vision provider; only the latest text description is retained by the renderer.
- Set `YOUTUBE_API_KEY` in `backend/.env` to let `research.youtube_search` verify and rank view counts through the YouTube Data API. Without it, NIVA returns a normal YouTube search URL and marks the result unverified.
- Browser media commands include `เล่นคลิป`, `พักคลิป`, `ปิดเสียง`, `เปิดเสียง`, and `เสียง 30%`.

## Office Workflow Preparation (v57)

The Workflow toolbar opens a generic Excel/CSV preparation workbench. Choose
columns, a record key, field names and a desired app/site; inspect validation
errors and save a local chat-scoped plan. This stage does not fill or submit
target forms. Background jobs now persist uncertain status across restarts
without automatically replaying commands. See [implementation and remaining
adapter work](docs/automation-preparation.md).

## Safety Rule

NIVA can inspect, plan, and prepare actions freely. Anything that controls a real browser page, desktop app, file system, terminal, camera, or voice-triggered action should stay behind visible approval, checkpoints, and audit logs until the permission system is mature.
