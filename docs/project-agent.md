# NIVA Project Agent

NIVA keeps the active coding goal, execution mode, scope, plan, changed files,
and test results in `.niva/project-session.json`. This runtime file stays local
and is excluded from Git.

## Bind NIVA to a project

Use **Choose project** above the command box in NIVA Desktop, then select the
project folder on this Mac. NIVA switches Project Intelligence, Coding Tool,
Project Agent, and Git operations to that folder immediately. No restart is
required. The most recent projects remain available in the same menu after the
app is reopened.

`backend/.env` can still define the initial fallback workspace for headless or
development use:

```env
PROJECT_WORKSPACE_PATH=/Users/your-name/path/to/project
```

After choosing the project, start a session and build the index with:

```text
นีว่า เริ่มโปรเจกต์นี้ในโหมด plan
นีว่า สร้างดัชนีและอธิบายโครงสร้างโปรเจกต์
```

Only one workspace is active at a time. Switching from the project menu clears
the old project's transient index and tool state before binding the new one.

## Modes

- `observe`: inspect the project without changing files.
- `plan`: index the project, analyze impact, and save a work plan.
- `execute`: run scoped edits and tests after per-action approval.
- `autopilot`: run approved edits inside the configured scope. Enabling this
  mode requires explicit owner approval.

Autopilot never changes environment files, dependency manifests, lock files,
container configuration, commits, pushes, or terminal commands automatically.

## Project intelligence and safety

- Adapters detect Python, Node/TypeScript, Rust, Go, Java/Kotlin, Swift, C/C++,
  and Make projects from their manifests and select test/lint/build commands.
- The code index stores symbols, imports, a local dependency graph, framework
  adapters, and available language servers. It never indexes secret files.
- Project checks run without a shell, with an executable allowlist, bounded
  timeout and output, workspace confinement, and cloud API keys removed.
- Repair loops accept up to five model-proposed attempts, verify each attempt
  with deterministic checks, stop on success, and roll back failed edits.
- Task and episodic memories are tagged with the active project so unrelated
  project context is not injected into another workspace.

## Example commands

```text
นีว่า เริ่มโปรเจกต์แก้หน้า dashboard วางแผนก่อน
นีว่า ขอดูสถานะโปรเจกต์
นีว่า เปลี่ยนเป็นโหมด execute
นีว่า เปลี่ยนเป็นโหมด autopilot ขอบเขต frontend และยืนยัน
นีว่า รันทดสอบและสรุป diff แต่ยังไม่ commit
```

Recommended flow:

```text
project_agent.start
project.index
project.context
project_agent.plan
project.impact_analysis
project_agent.execute
coding.test
coding.diff
project_agent.finish
```
