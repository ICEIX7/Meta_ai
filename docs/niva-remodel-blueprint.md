# NIVA Remodel Blueprint

NIVA is being remodeled from a dashboard assistant into a Mac-resident AI control layer. The product target is simple: call NIVA by voice or text, let it understand what you mean, run the right tool on the Mac/browser/app, and answer back naturally with text and voice.

## Product Direction

NIVA is desktop-first and offline-first. The Next.js codebase is retained as the Electron renderer, not as a required public website. A normal user launches the NIVA app; Electron loads local static assets and starts the local backend when necessary.

- Offline: local Ollama chat, local memory, local file workflows, and approved Mac app actions.
- Online when available: Gemini/OpenAI/Typhoon, website navigation, live search, maps, music streaming, and web citations.
- Automatic fallback: when a cloud provider is unreachable or out of quota, conversation falls back to Ollama and remains local until the user selects a cloud model again.

## Product Shape

NIVA should feel like a small local AI living on the machine, not a normal chatbot.

- Voice wake: user calls NIVA, speaks naturally, and NIVA sends the transcript automatically when listening ends.
- Voice reply: NIVA answers with a female Thai voice style, skips emoji names, and speaks in a concise human rhythm.
- Browser control: NIVA can open websites, search inside the current website, click visible buttons, type into inputs, scroll, extract page context, and continue after navigation.
- Desktop control: NIVA can open/close Mac apps through the desktop bridge, with approval for risky operations.
- Music flow: when the user says they want music, NIVA should choose a music service if the user named one, otherwise ask or use the saved default, search the song/artist, and open the first playable result when approved.
- Health questions: NIVA gives general information, avoids diagnosis, and opens trusted reference searches or source pages for the user.
- Excel/doc work: NIVA prepares spreadsheet edits, asks for missing file/sheet/range details, and only applies edits through an approved tool path.
- Memory: NIVA remembers account-local preferences, active chat threads, selected model/provider, UI position, voice settings, and repeated user choices.

## Runtime Layers

### 1. Surfaces

- Desktop renderer: local bundled control room for chat, product status, model settings, memory, planner, task graph, tools, and desktop runtime.
- Browser extension: compact page-aware command layer injected into every website.
- Desktop app: Electron shell that should become the always-on Mac host with tray, shortcut, voice wake, and native app bridge.

### 2. Backend Brain

- `app/intent/router.py`: detects clear commands before calling the LLM.
- `app/ai_os/service.py`: orchestrates context, intent, model profile, checkpoint, action response, and memory.
- `app/llm/task_router.py`: chooses fast/smart/pro runtime profile by task type.
- `app/runtime/service.py`: model health, provider switching, desktop app calls, camera/vision, and runtime readiness.

### 3. Action Tools

- Browser actions run in the extension because it has DOM access.
- Desktop actions run through the backend/Electron bridge because they affect macOS.
- Files, terminal, VS Code, and Excel should run through dedicated tools with permission policy and audit logs.
- Medical references should use browser search/reference tools and never fabricate citations.

## Command Contract

NIVA should route these intents consistently:

| User phrase | Intent | Action |
| --- | --- | --- |
| `เปิด YouTube` | `open_url` | `browser.navigate_to_url` |
| `อยากฟังเพลง the weeknd` | `open_url` | YouTube/selected music platform search with optional autoplay |
| `ค้นหา valorant ใน roblox` | `browser_search` | platform search URL or current-page search input |
| `วิเคราะห์หน้านี้` | `browser_analyze` | LLM with active page context |
| `เปิด Excel` | `desktop_app` | `desktop.open_app` with approval |
| `แก้ไฟล์ Excel นี้` | `spreadsheet_edit` | prepare spreadsheet edit with approval |
| `ปวดหัวมากต้องทำยังไง` | `medical_reference` | cautious answer plus reference-search action |
| `วิเคราะห์รูปนี้` | `vision_command` | vision provider route |
| `จำไว้ว่า...` | `remember` | long-term memory write |

## Reliability Rules

- Do deterministic browser/desktop/search routing before LLM calls.
- Never let a text-only model pretend it saw image pixels.
- Store runtime model selection locally in each surface and sync it to backend when available.
- If an action succeeds, respond with a clear success message, not raw JSON.
- If model routing fails, explain the real setup issue and give the next fix.
- If the user asks to click/type, use visible text selectors first and avoid positional selectors.
- If intent is ambiguous, ask one short choice question instead of guessing dangerously.

## Next Build Order

1. Harden browser extension command execution across websites: search inputs, click visible labels, post-navigation follow-up actions, and safer result autoplay.
2. Make desktop app the real resident host: tray icon, global shortcut, voice wake, background backend status, and system permission checks.
3. Add a real Excel adapter: list workbooks/sheets/ranges, preview edits, apply approved changes, and save.
4. Add source-backed answer mode: search/open trusted pages, extract snippets, then answer with citations.
5. Add persistent account profiles: local SQLite user/account table plus per-account memory and chat threads.
6. Add streaming everywhere: backend stream, web stream, extension stream, desktop stream, avatar lip sync.
7. Add audit and replay: every action records command, intent, approval, result, model, and timestamp.
