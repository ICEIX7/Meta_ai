# AI-OS Backend

AI-OS Backend คือ backend สำหรับผู้ช่วย AI ที่ตั้งใจให้ควบคุมเครื่องส่วนตัวได้ทั้งผ่านข้อความและเสียงในอนาคต เป้าหมายคือให้ AI รับคำสั่งจากผู้ใช้, เข้าใจ context ของ desktop/browser/app ที่เปิดอยู่, วางแผนงาน, เลือก tool ที่เหมาะสม, สั่งงานโปรแกรมหรือเว็บ, แล้วตอบกลับได้ทั้ง text และ voice

โปรเจกต์นี้กำลังสร้างไปทาง “AI Operating System” สำหรับเครื่อง local: ไม่ใช่แค่ chatbot แต่เป็น agent ที่มองภาพรวมของงานที่กำลังทำอยู่และช่วยลงมือทำงานแทนได้

## เป้าหมายหลัก

- รับคำสั่งจากผู้ใช้ผ่าน text และต่อไปผ่าน voice
- ใช้ LLM ได้หลาย provider: Ollama, OpenAI, Gemini
- อ่าน context ของเครื่อง เช่น app ที่ focus, browser tabs, VSCode workspace, terminal state
- วางแผนงานเป็น task/action ที่ execute ได้
- เรียก tools เพื่อควบคุม browser, filesystem, terminal, desktop, VSCode
- เก็บ memory ของบทสนทนาและงานที่ทำ
- รองรับ plugin/tool package ในอนาคต
- พัฒนาไปสู่ multi-agent และ desktop automation เต็มรูปแบบ

## Current Status

สถานะล่าสุดของ backend:

- Test suite ผ่าน: `153 passed`
- Phase 1 Core Foundation: เสร็จแล้ว
- Phase 2 Executor Refactor: เสร็จแล้ว
- Phase 3 Tool Platform: เสร็จแล้วในระดับ backend tools
- Phase 4 Agent: agent service, reflection, long-term memory, self-correction ใช้งานเบื้องต้นและมี test แล้ว
- Phase 5 Planning 2.0: capability matching, cost estimation, dynamic planning ใช้งานเบื้องต้นแล้ว
- Phase 6 Plugin System: manifest-based plugin system ใช้งานเบื้องต้นแล้ว
- Phase 7 Production: streaming, checkpoint, resume, monitoring, permissions ใช้งานเบื้องต้นแล้ว
- Phase 8 AI-OS: multi-agent, desktop automation orchestration, AI-OS service/API ใช้งานเบื้องต้นแล้ว
- Phase Frontend Dashboard: Next.js dashboard หน้า Login, Chat, Planner, Task Graph, Tool Monitor, Memory Viewer, Settings ใช้งานเบื้องต้นแล้ว
- Phase Browser Popup Assistant: Chrome/Edge extension popup chat สำหรับทุกเว็บ/tab ปกติ ต่อ backend `/os/run` และส่ง page context ได้แล้ว

รายละเอียด roadmap อยู่ที่ `tests/docs/roadmap.md`

## High-Level Flow

```text
User text/voice
    |
    v
API / Agent Service
    |
    v
Memory + Context Snapshot
    |
    v
Planner + Prompt System + LLM
    |
    v
Plan -> Tasks -> Actions
    |
    v
Executor + Scheduler + Variable Resolver
    |
    v
Dispatcher
    |
    v
Tool Registry -> Browser / Filesystem / Terminal / Desktop / VSCode
    |
    v
Execution Results
    |
    v
Summary + LLM Response
    |
    v
Text response now, voice response later
```

## Roadmap

### Phase 1: Core Foundation

Status: done

Phase นี้คือฐานของระบบ AI-OS Backend ทั้งหมด เป็นส่วนที่ทำให้ระบบมี model, prompt, memory, context, scheduler และ resolver ที่ทำงานร่วมกันได้

- Planner: แปลง output จาก LLM ให้เป็น plan ที่ execute ได้
- Prompt System: สร้าง prompt จาก system prompt, context, history, tool results และ user input
- Models: schema หลักของ plan/task/action/result/context/memory
- Memory: เก็บ history ของ user/assistant และดึง recent memory
- Context: snapshot สถานะ desktop/browser/vscode/terminal
- Scheduler: เรียง task ตาม dependency และจัดกลุ่ม task ที่รัน parallel ได้
- Variable Resolver: resolve ค่า `${...}` จาก execution context
- Import hygiene guard: test ที่ import ทุก module ใต้ `app` เพื่อกัน stale file/import พังเงียบ

### Phase 2: Executor Refactor

Status: done

Phase นี้ทำให้ระบบ execute plan ได้เป็นระบบมากขึ้น

- Registry: registry กลางสำหรับ tools
- Metadata: metadata ของ tool เช่น capability, description, input/output schema, examples
- Validator: validate input ก่อน execute tool
- Executor Integration: executor ใช้ scheduler, resolver, dispatcher, context, event bus
- Refactor Tests: เพิ่ม tests ครอบ executor, validation, retry, timeout, parallel execution, output alias, event flow

จุดสำคัญ:

- `Executor` รองรับทั้งแบบมี registry เพื่อ validate tool และแบบไม่มี registry เพื่อใช้ fake dispatcher ใน tests
- `ExecutorDispatcher` map action แบบ `browser.tabs` ไปหา tool ชื่อ `browser` และ inject `action="tabs"` ให้ tool

### Phase 3: Tool Platform

Status: done

Tool Platform คือชั้นที่ทำให้ AI ลงมือทำงานจริงกับเครื่องหรือเว็บได้

ทำแล้ว:

- Browser Tool: อ่าน browser tabs และ active tab ผ่าน browser provider
- Filesystem Tool: read/write/list/exists ไฟล์ local
- Terminal Tool: run shell command และคืน stdout/stderr/returncode
- VSCode Tool: อ่าน active file ผ่าน VSCode provider
- LLM Tool: รองรับ chat, summary, extract, classify, transform
- Desktop Tool: อ่าน focused app/running apps, open/close app, clipboard get/set, notification, keyboard, hotkey, mouse click, window names

ทำต่อใน production hardening:

- เพิ่ม human approval workflow จริงสำหรับ action ที่เสี่ยงสูง

### Phase 4: Agent

Status: backend primitives done

Agent คือส่วนที่รวม planner, executor, memory, context และ LLM response เข้าด้วยกัน

ทำแล้ว:

- `AgentService.ask()` รับข้อความ, เก็บ memory, plan, execute, summarize result, build prompt, ตอบกลับ
- `AgentService.run()` รองรับทั้ง plan ที่ไม่มี tasks และ plan ที่มี executable tasks
- `app/agent/agent.py` delegate ไป `AgentService`
- Reflection: วิเคราะห์ `ExecutorResult` ว่าสำเร็จหรือต้อง retry
- Long-term Memory: เก็บ memory แบบ tagged records และ search จาก content/tag
- Self Correction: สร้าง corrected plan โดยเพิ่ม retry ให้ actions เมื่อ execution มี failure

ยังต้องทำ:

- voice input/output integration
- reflection ที่ใช้ LLM วิเคราะห์เชิงลึก
- long-term memory แบบ persistent database/vector search
- self-correction แบบ re-planning จริง ไม่ใช่แค่ retry policy

### Phase 5: Planning 2.0

Status: backend primitives done

Planning 2.0 คือการทำให้ planner ฉลาดขึ้น ไม่ใช่แค่ parse JSON จาก LLM

ทำแล้ว:

- Capability Matching: match `Task.capability` กับ tools ที่อยู่ใน registry
- Cost Estimation: estimate cost ของ task/plan จาก capability และจำนวน actions
- Dynamic Planning: วิเคราะห์ plan ว่า task ไหน executable หรือ blocked และสร้าง executable-only plan ได้

ยังต้องทำ:

- Re-planning เมื่อ tool fail
- permission-aware planning

### Phase 6: Plugin System

Status: backend primitives done

เป้าหมายคือให้ AI-OS เพิ่ม tool/plugin ภายนอกได้

ทำแล้ว:

- Plugin Loader
- Tool Packages
- External Extensions
- plugin manifest
- plugin permission model

หมายเหตุ:

- plugin system ตอนนี้เป็น manifest-based เพื่อเลี่ยง arbitrary code execution
- รองรับ static plugin tools และ external endpoint descriptors
- plugin ที่ขอ permission นอก allowlist จะโหลดไม่ผ่าน

ยังต้องทำต่อ:

- dynamic plugin runtime แบบ sandboxed
- plugin marketplace/discovery
- signed plugins

### Phase 7: Production

Status: backend primitives done

เป้าหมายคือทำให้ระบบใช้จริงได้มั่นคง

ทำแล้ว:

- Streaming response
- Checkpoint
- Resume
- Monitoring
- Permissions
- Audit log สำหรับ action permission decisions
- secret redaction ใน audit arguments
- high-risk actions ต้องมี `approved=True`
- denylist สำหรับ terminal command ที่อันตราย
- filesystem path guard สำหรับ path นอก workspace

ยังต้องทำ:

- background jobs
- persistent checkpoint store
- production metrics exporter

### Phase 8: AI-OS

Status: backend primitives done

เป้าหมายสุดท้ายคือ full AI operating system layer

ทำแล้ว:

- Multi-Agent: orchestrator สำหรับ register agent, route task ตาม capability หรือ assigned agent
- Desktop Automation: service ที่แปลง explicit desktop steps เป็น executable desktop plan พร้อม approval flag
- Full AI Operating System: `AIOSService` รวม text command, context snapshot, agent execution, checkpoint และ API `/os/run`

ยังต้องทำ:

- voice-first UX
- visual context understanding
- app/web automation ที่ควบคุมงานได้จริง
- persistent runtime state สำหรับ full desktop session

## Folder Structure

### `app/`

source code หลักของ backend

### `app/main.py`

FastAPI application entrypoint

- สร้าง `FastAPI`
- include chat, health, และ AI-OS router
- include dashboard API router
- มี root endpoint `/`

### `app/api/`

HTTP API layer

- `chat.py`: endpoint `/chat` สำหรับรับ `ChatRequest` แล้วตอบ `ChatResponse`
- `chat.py`: endpoint `/chat/stream` สำหรับ streaming text response
- `health.py`: health endpoint
- `ai_os.py`: endpoint `/os/run` สำหรับส่งคำสั่งเข้า AI-OS service
- `dashboard.py`: endpoint `/dashboard/*` สำหรับ frontend dashboard

### `app/schemas/`

schema สำหรับ API request/response

- `chat.py`: `ChatRequest`, `ChatResponse`
- `ai_os.py`: `AIOSCommandRequest`
- `dashboard.py`: `PlannerPreviewRequest`

### `app/config/`

configuration ของระบบใหม่

- `settings.py`: ใช้ `pydantic-settings`, อ่าน `.env`, เลือก LLM provider และ model

Environment ที่เกี่ยวข้อง:

```text
llm_provider=typhoon
ollama_base_url=http://127.0.0.1:11434
ollama_model=qwen3:8b
ollama_fast_model=qwen2.5:3b
ollama_smart_model=qwen3:8b
ollama_vision_model=llava
openai_api_key=
openai_model=gpt-5
gemini_api_key=
gemini_model=gemini-2.5-flash
gemini_flash_model=gemini-3.5-flash-lite
gemini_pro_model=gemini-2.5-pro
```

หมายเหตุ: Ollama, OpenAI, Gemini, Typhoon, และ OpenAI-compatible provider ใช้งานผ่าน HTTP ได้แล้วเมื่อ config/API key พร้อม
ถ้าแนบรูป Backend จะพยายาม route ไป vision provider อัตโนมัติ เช่น Gemini/OpenAI vision หรือ Ollama model ตาม `ollama_vision_model`

### `app/core/`

core utilities รุ่นแรกของ project

- `config.py`: settings รุ่นเก่าที่เหลือไว้เพื่อ compatibility
- `llm.py`: compatibility wrapper ที่ delegate ไป `app/llm/service.py`
- `logger.py`: logging helper placeholder
- `message.py`: message helper placeholder
- `parser.py`: parser helper placeholder
- `prompt.py`: prompt helper placeholder

หมายเหตุ: LLM path หลักคือ `app/llm/service.py`; `app/core/llm.py` ไม่มี direct Ollama client แล้ว

### `app/llm/`

LLM provider abstraction

- `service.py`: `LLMService.chat()` เรียก provider ปัจจุบัน
- `factory.py`: เลือก provider จาก settings หรือ override provider ใน tests
- `providers/base.py`: base interface ของ provider
- `providers/ollama.py`: provider จริงสำหรับ Ollama HTTP API
- `providers/openai.py`: provider จริงสำหรับ OpenAI Chat Completions API
- `providers/gemini.py`: provider จริงสำหรับ Gemini Generate Content API

แนวคิด:

```text
LLMService -> get_llm_provider() -> Ollama/OpenAI/Gemini provider
```

### `app/planner/`

แปลง user request เป็น executable plan

- `models.py`: canonical models ของ `Action`, `Task`, `TaskStatus`, `Plan`
- `parser.py`: parse JSON text จาก LLM เป็น `Plan`
- `prompt.py`: โหลด system/tool prompt สำหรับ planner
- `service.py`: สร้าง prompt, เรียก LLM, parse response เป็น `Plan`
- `planner.py`: wrapper ที่ delegate ไป `PlannerService`
- `cost.py`: estimate task/plan cost สำหรับ Planning 2.0
- `dynamic.py`: analyze plan readiness, missing capabilities, executable/blocked tasks
- `reasoner.py`: readiness helper ที่ใช้ dynamic planner

Canonical model ของ plan อยู่ที่ `app.planner.models.Plan`

### `app/prompt/`

สร้าง prompt สำหรับ response generation

- `builder.py`: รวม system prompt, context, history, tool results, user input
- `formatter.py`: format context และ memory history เป็น text
- `renderer.py`: render prompt สุดท้าย
- `models.py`: prompt-related models

### `app/prompts/`

prompt templates

- `planner/system.txt`: system prompt สำหรับ planner
- `planner.txt`: planner prompt รุ่นเก่า/placeholder
- `chat.txt`: chat prompt
- `memory.txt`: memory prompt placeholder
- `summarizer.txt`: summarizer prompt placeholder
- `tool.txt`: tool prompt placeholder

### `app/memory/`

short-term memory ของบทสนทนา

- `models.py`: `MemoryMessage`, `LongTermMemory`
- `repository.py`: short-term memory แบบ in-process และ long-term memory แบบ tagged records ที่ persist ลง SQLite ได้
- `policy.py`: policy เช่น recent memory
- `service.py`: public service สำหรับ add/history/recent/clear/remember/search
- `store.py`: placeholder สำหรับ memory store/vector store ที่ลึกขึ้นในอนาคต

ตอนนี้ long-term memory ใช้ SQLite ผ่าน `memory_db_path` ใน `.env` ได้แล้ว ค่าเริ่มต้นคือ `data/niva_memory.sqlite3` แต่ยังไม่ใช่ vector memory, semantic search, หรือ account-scale memory store

### `app/context/`

context snapshot ของเครื่อง

- `context.py`: `AIContext` dataclass รวม desktop/browser/vscode/terminal/memory
- `models.py`: `DesktopState`, `BrowserState`, `VSCodeState`, `TerminalState`, `ContextState`
- `manager.py`: รวม scanner ต่าง ๆ แล้วสร้าง snapshot
- `scanner.py`: base scanner interface
- `scanners/desktop.py`: scan focused app/running apps
- `scanners/browser.py`: scan browser state
- `scanners/vscode.py`: placeholder สำหรับ VSCode scanner

### `app/providers/`

provider ที่คุยกับระบบภายนอกจริง

#### `app/providers/browser/`

- `chrome_cdp.py`: อ่าน Chrome tabs ผ่าน Chrome DevTools Protocol ที่ `127.0.0.1:9222`
- `apple_script.py`: browser provider ผ่าน AppleScript
- `__init__.py`: export browser provider

#### `app/providers/desktop/`

- `macos.py`: ใช้ `osascript` เพื่ออ่าน focused app และ running apps บน macOS

#### `app/providers/vscode/`

- `macos.py`: provider สำหรับข้อมูล VSCode บน macOS

### `app/executor/`

execute plan ที่ planner สร้าง

- `models.py`: `ExecutorResult`, `ExecutorStatus`
- `executor.py`: core executor, run task/action, retry, timeout, event publish, context store
- `dispatcher.py`: map action type ไปหา tool แล้ว execute
- `scheduler.py`: dependency scheduler และ parallel group scheduler
- `resolver.py`: resolve variable เช่น `${browser.tabs}` จาก execution context
- `context.py`: runtime key/value context สำหรับ output ของ actions
- `events.py`: event bus สำหรับ executor
- `service.py`: service wrapper ของ executor

ตัวอย่าง action:

```json
{
  "type": "browser.tabs",
  "input": {}
}
```

dispatcher จะหา tool ชื่อ `browser` และส่ง input เพิ่มเป็น:

```json
{
  "action": "tabs"
}
```

### `app/tools/`

tool platform

- `base.py`: base class ของ tool
- `registry.py`: registry กลางของ tools
- `metadata.py`: metadata/schema/examples ของ tool
- `validator.py`: validate input ตาม metadata
- `runtime.py`: validate + execute tool
- `service.py`: service helper สำหรับ tool validation
- `models.py`: `ToolCall`
- `validation.py`: validation placeholder
- `__init__.py`: register global tools

#### `app/tools/browser/`

- `tool.py`: `BrowserTool`, รองรับ `tabs` และ `active_tab`

#### `app/tools/filesystem/`

- `tool.py`: `FilesystemTool`, รองรับ `read`, `write`, `list`, `exists`

#### `app/tools/terminal/`

- `tool.py`: `TerminalTool`, รองรับ `run`

#### `app/tools/desktop/`

- `tool.py`: `DesktopTool`, รองรับ `focused_app`, `running_apps`, `open_app`, `close_app`, `clipboard_get`, `clipboard_set`, `notification`, `keystroke`, `hotkey`, `mouse_click`, `window_names`
- `open_app.py`: tool สำหรับเปิด macOS app
- `keyboard.py`, `mouse.py`, `clipboard.py`, `notification.py`, `window.py`, `close_app.py`: placeholders สำหรับ desktop automation ต่อไป

#### `app/tools/vscode/`

- `tool.py`: `VSCodeTool`, รองรับ `active_file`

#### `app/tools/llm/`

- `tool.py`: `LLMTool`, รองรับ `chat`, `summary`, `extract`, `classify`, `transform`

### `app/capability/`

Planning 2.0 layer สำหรับ match capability กับ tools

- `models.py`: `Capability`, `CapabilityMatch`
- `registry.py`: สร้าง list capability จาก tool registry
- `engine.py`: match `Task.capability` กับ registered tools

### `app/plugins/`

Plugin system แบบ manifest-based

- `models.py`: `PluginManifest`, `PluginToolDefinition`, `LoadedPlugin`
- `loader.py`: โหลด plugin manifest จาก JSON file/directory
- `tool.py`: `PluginTool` สำหรับ static response และ external endpoint descriptor
- `registry.py`: register plugin tools เข้า `ToolRegistry` พร้อม metadata และ permission checks
- `service.py`: service wrapper สำหรับ load/list plugins

### `app/multi_agent/`

Multi-agent orchestration primitives

- `models.py`: `AgentRole`, `AgentTask`, `RoutedAgentResult`, `MultiAgentResult`
- `orchestrator.py`: register/unregister agents, route tasks ตาม capability หรือ assigned agent, run tasks แบบ sequential

ตอนนี้มี default agent ที่ delegate ไป `AgentService` เพื่อเป็นฐานก่อนแยก specialist agents จริง

### `app/automation/`

Desktop automation orchestration layer

- `models.py`: `DesktopAutomationStep`, `DesktopAutomationResult`
- `service.py`: แปลง desktop automation steps เป็น `Plan` ที่ใช้ action แบบ `desktop.open_app`, `desktop.notification`, `desktop.hotkey` ฯลฯ แล้วส่งเข้า executor

หมายเหตุ: service นี้ใส่ `approved=True` สำหรับ explicit automation steps เพื่อให้ผ่าน permission layer เฉพาะกรณีที่ backend สร้างจากคำสั่ง automation ที่ตั้งใจไว้

### `app/ai_os/`

AI-OS service layer

- `models.py`: `AIOSRequest`, `AIOSResult`
- `service.py`: รวม context snapshot, agent run/execute, checkpoint create/complete และคืนผลลัพธ์ให้ API

### `app/streaming/`

Streaming primitives

- `service.py`: stream text response เป็น chunks สำหรับ `/chat/stream`

### `app/checkpoints/`

Checkpoint/resume primitives

- `models.py`: `ExecutionCheckpoint`, checkpoint status
- `store.py`: in-memory checkpoint store สำหรับ create/complete/fail/list
- `resume.py`: resume pending checkpoint ผ่าน executor service

### `app/monitoring/`

Monitoring primitives

- `models.py`: `MetricSnapshot`, `HealthSnapshot`
- `service.py`: counters, executor event tracking, health snapshot

### `app/agent/`

agent orchestration layer

- `service.py`: รวม memory, planner, executor, context, prompt builder, LLM response
- `agent.py`: wrapper ที่ delegate ไป `agent_service`
- `models.py`: `AgentResult`, `AgentReflection`, `AgentRun`
- `reflection.py`: วิเคราะห์ผล executor และบอกว่าควร retry หรือไม่
- `correction.py`: self-correction เบื้องต้นโดย clone plan และเพิ่ม retry ให้ actions
- `summary.py`: summarize executor results เป็น text
- `builders/execution_summary.py`: builder สำหรับ execution summary
- `prompts/execution_summary.py`: prompt สำหรับ summary

### `app/actions/`

action dispatcher รุ่นแรก/utility

- `dispatcher.py`: action dispatch helper ที่ยังใช้ใน tests

### `app/events/`

event system

- `event.py`: event model/helper
- `bus.py`: publish/subscribe event bus
- `types.py`: event type enum
- `dispatcher.py`: placeholder สำหรับ event dispatcher

### `app/contracts/`

public contracts รุ่นแรก

- `action.py`: action contract
- `capability.py`: capability contract
- `context.py`: context contract
- `response.py`: agent response contract
- `tool.py`: tool result contract

หมายเหตุ: plan contract เก่าถูกลบแล้ว เพราะ canonical plan อยู่ที่ `app/planner/models.py`

### `app/interfaces/`

abstract interfaces

- `browser.py`: browser provider interface
- `browser_provider.py`: browser provider contract รุ่นเก่า
- `desktop.py`: desktop provider interface
- `executor.py`: executor interface
- `llm.py`: LLM interface placeholder
- `planner.py`: planner interface
- `scanner.py`: scanner interface
- `tool.py`: tool interface

### `tests/`

test suite ของ backend

- `unit/`: unit tests
- `integration/`: integration tests
- `contracts/`: contract tests
- `fakes/`: fake providers เช่น fake LLM
- `docs/`: docs/roadmap
- `unit/test_imports.py`: import guard เพื่อเช็กว่า module ใต้ `app` import ได้ครบ

## How To Run

ติดตั้ง dependency:

```bash
uv sync
```

รัน test:

```bash
uv run pytest
```

รัน backend:

```bash
uv run uvicorn app.main:app --reload
```

API หลัก:

```text
GET  /
POST /chat
POST /chat/stream
POST /os/run
GET  /dashboard/status
GET  /dashboard/tools
GET  /dashboard/memory
GET  /dashboard/settings
POST /dashboard/planner/preview
```

ตัวอย่าง `/chat`:

```json
{
  "message": "ช่วยสรุปเว็บที่เปิดอยู่"
}
```

ตัวอย่าง `/os/run`:

```json
{
  "command": "เปิด Notes แล้วแจ้งเตือนว่าพร้อมทำงาน",
  "checkpoint": true
}
```

## LLM Providers

### Ollama

สถานะ: ใช้งานจริง

ตั้งค่า `.env`:

```text
llm_provider=ollama
ollama_base_url=http://127.0.0.1:11434
ollama_model=qwen3:8b
ollama_fast_model=qwen2.5:3b
ollama_smart_model=qwen3:8b
ollama_vision_model=llava
```

ต้องเปิด Ollama local ก่อน

สำหรับวิเคราะห์รูปให้ติดตั้ง vision model ด้วย:

```bash
ollama pull llava
```

### OpenAI

สถานะ: ใช้งานจริงผ่าน OpenAI Chat Completions HTTP API เมื่อมี API key

ตั้งใจให้ใช้:

```text
llm_provider=openai
openai_api_key=...
openai_model=gpt-5
```

### Gemini

สถานะ: ใช้งานจริงผ่าน Gemini Generate Content HTTP API เมื่อมี API key

ตั้งใจให้ใช้:

```text
llm_provider=gemini
gemini_api_key=...
gemini_model=gemini-2.5-flash
gemini_flash_model=gemini-3.5-flash-lite
gemini_pro_model=gemini-2.5-pro
```

เลือก Runtime profile `Pro` เพื่อใช้ `gemini_pro_model` โดยตรง ถ้าเจอ 429 แปลว่า quota/rate limit ของ Gemini Pro ไม่พอ ต้องรอหรือเพิ่ม quota ใน Google AI Studio/Google Cloud.

## Browser Integration

Chrome provider อ่าน tab ผ่าน Chrome DevTools Protocol:

```text
http://127.0.0.1:9222/json
```

ถ้าต้องการให้ browser scanner เห็น tabs จริง ต้องเปิด Chrome ด้วย remote debugging port

ตัวอย่าง:

```bash
/Applications/Google\ Chrome.app/Contents/MacOS/Google\ Chrome --remote-debugging-port=9222
```

## Important Design Notes

- `Plan` ที่ใช้จริงอยู่ที่ `app.planner.models.Plan`
- `Action.type` ใช้รูปแบบ `tool.action` เช่น `browser.tabs`, `filesystem.read`, `terminal.run`
- `ExecutorDispatcher` จะเลือก tool จาก prefix ก่อนจุด เช่น `browser`
- suffix หลังจุดจะกลายเป็น `arguments["action"]` ถ้า input ยังไม่มี action
- tool registry เป็นหัวใจของ Phase 3 และ capability matching
- context/memory/prompt ทำงานร่วมกันเพื่อให้ AI ตอบแบบรู้สถานะปัจจุบัน
- `/os/run` เป็น entrypoint ระดับ AI-OS สำหรับรับ command แล้วส่งเข้า agent พร้อม context/checkpoint

## What Is Still Missing

สิ่งสำคัญที่ยังต้องทำต่อ:

- voice input/output
- visual context understanding เช่น screenshot/OCR/vision model
- browser automation ที่ลงมือคลิก/พิมพ์ในเว็บได้จริง
- persistent database สำหรับ memory/checkpoints/audit
- human approval UX สำหรับ action เสี่ยงสูง
- sandboxed plugin runtime
- multi-agent specialist roles ที่แยก planner/browser/desktop/coder จริง

## Safety Direction

เพราะระบบนี้จะควบคุมเครื่องจริงได้ ต่อไปควรมี safety layer ก่อนเปิด desktop automation เต็มรูปแบบ:

- allowlist/denylist command
- confirmation สำหรับ destructive action
- sandbox สำหรับ filesystem
- permission scope ต่อ tool
- audit log ทุก action
- dry-run mode
- user approval สำหรับ command หรือ app automation ที่เสี่ยง

ตอนนี้ safety layer พื้นฐานอยู่ที่ `app/permissions/` และถูกเรียกจาก `ExecutorDispatcher` ก่อน execute tool จริง

## Development Rule Of Thumb

ทุก feature ใหม่ควรมีอย่างน้อย:

- model/schema ที่ชัดเจน
- tool metadata
- unit test
- integration test ถ้าแตะ executor/agent
- import guard ต้องยังผ่าน
- `uv run pytest` ต้องเขียว
