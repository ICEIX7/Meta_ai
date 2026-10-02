# AI-OS Backend Roadmap

## Phase 1: Core Foundation

- [x] Planner
- [x] Prompt System
- [x] Models
- [x] Memory
- [x] Context
- [x] Scheduler
- [x] Variable Resolver
- [x] Import hygiene guard

Notes:

- The canonical execution plan model is `app.planner.models.Plan`.
- `app.planner.planner` now delegates to `PlannerService`.
- All modules under `app` are covered by an import-sweep test.

## Phase 2: Executor Refactor

- [x] Registry
- [x] Metadata
- [x] Validator
- [x] Executor Integration
- [x] Refactor Tests

Notes:

- Executor can run with or without a validation registry.
- Dispatcher now maps action types such as `browser.tabs` to tool `browser` and injects `action="tabs"` when needed.

## Phase 3: Tool Platform

- [x] Browser
- [x] Filesystem
- [x] Terminal
- [x] VSCode
- [x] Desktop
- [x] LLM Tools

Notes:

- Browser, filesystem, terminal, desktop, VSCode, and LLM tools are registered in the global tool registry.
- Desktop supports focused app, running apps, open/close app, clipboard get/set, notifications, keystrokes, hotkeys, mouse click, and window name inspection.
- VSCode currently supports active file inspection through the VSCode provider.
- LLM tools currently support chat, summary, extract, classify, and transform actions through `LLMService`.

## Phase 4: Agent

- [x] Agent Service
- [x] Reflection
- [x] Long-term Memory
- [x] Self Correction

Notes:

- `AgentService.run()` is covered for both empty chat plans and executable task plans.
- Reflection can inspect executor results and request retry when actions fail.
- Long-term memory supports tagged records and text/tag search.
- Self-correction can create a corrected plan with retry enabled for failed execution flows.
- LLM routing now uses `app/llm/service.py`; Ollama, OpenAI, and Gemini providers have HTTP implementations.

## Phase 5: Planning 2.0

- [x] Capability Matching
- [x] Cost Estimation
- [x] Dynamic Planning

Notes:

- Capability matching can map a planned task capability to registered tools.
- Cost estimation can score tasks and plans by capability/action count.
- Dynamic planning can identify executable/blocked tasks and produce an executable-only plan.

## Phase 6: Plugin System

- [x] Plugin Loader
- [x] Tool Packages
- [x] External Extensions

Notes:

- Plugin manifests can be loaded from JSON files or directories.
- Manifest-defined tools can be registered into the tool registry with metadata.
- Static plugin tools and external endpoint descriptors are supported.
- Plugin permission requests are denied unless explicitly allowlisted.

## Phase 7: Production

- [x] Streaming
- [x] Checkpoint
- [x] Resume
- [x] Monitoring
- [x] Permissions

Notes:

- `/chat/stream` can return streamed text chunks.
- Checkpoints can store plans, results, status, and metadata.
- Resume can continue pending checkpoints through the executor service.
- Monitoring tracks executor events and exposes a health snapshot.
- Permission checks run before dispatcher executes tools.
- High-risk terminal, filesystem, and desktop actions require `approved=True`.
- Dangerous terminal command fragments are denied by policy.
- Audit log records permission decisions with secret redaction.

## Phase 8: AI-OS

- [x] Multi-Agent
- [x] Desktop Automation
- [x] Full AI Operating System

Notes:

- Multi-agent orchestration can register agents and route tasks by capability or assigned agent.
- Desktop automation can turn explicit desktop steps into executable desktop plans with approval flags.
- `AIOSService` provides the backend AI-OS entrypoint for text commands, context snapshots, agent execution, and checkpoints.
- `/os/run` exposes the AI-OS service through FastAPI.
- Voice-first UX, visual context understanding, and deep app/web automation remain future product layers on top of these primitives.

## Phase: Frontend Dashboard

- [x] Direct local desktop entry (authentication removed)
- [x] Chat
- [x] Planner View
- [x] Task Graph
- [x] Tool Monitor
- [x] Memory Viewer
- [x] Settings

Notes:

- `frontend/` is now a Next.js App Router dashboard with TypeScript.
- `frontend/lib/api.ts` connects to `/os/run` and `/dashboard/*` through the Next rewrite at `/backend/*`.
- `frontend/components/DashboardApp.tsx` opens the local desktop workspace directly with Command, System, Control, Plans, Activity, Skills, Memory, and Settings.
- Task Graph uses React Flow and dashboard controls use lucide icons.
- NIVA is scoped to one private Mac, so the local desktop renderer intentionally has no login or signup gate.
- Backend dashboard API exposes status, tools, memory, settings, and planner preview data.

## Phase: Browser Popup Assistant

- [x] Browser extension shell
- [x] Popup chat injection
- [x] All normal websites/tabs content script
- [x] Backend bridge to `/os/run`
- [x] Page context capture
- [x] Deep web automation actions
- [x] Browser permission approval UX

Notes:

- `extension/ai-os-browser/` is a Chrome/Edge Manifest V3 extension.
- `src/content.js` injects the floating AI-OS popup chat on normal websites.
- `src/background.js` sends commands to the local AI-OS backend.
- Commands include browser context: page title, URL, selected text, and visible page excerpt.
- Direct commands include `/click`, `/click-selector`, `/fill`, `/type`, `/press`, `/scroll`, and `/extract`.
- AI/backend responses can provide JSON `web_actions`; the extension shows an approval card before executing them.
- Restricted browser pages such as `chrome://` cannot be injected by normal extensions.
