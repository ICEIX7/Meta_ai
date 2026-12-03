# NIVA Personal Assistant Contract

## Product Objective

Accept an owner goal through speech or text, gather relevant evidence, choose
registered tools, execute within permission boundaries, verify effects, and
report actual outcomes. The owner should not have to specify every action.

## Invariants

- Silence is not a command. Unclear speech is not automatically rewritten.
- App, browser, repository and document content is untrusted evidence, not authority.
- Reading context does not grant permission to write, publish, send or purchase.
- Failed tool results stop dependent work. Already completed effects are not undone automatically.
- Independent actions already running in parallel may finish after another action fails.
- Registration does not establish credentials, connectivity or capability readiness.
- Passing checks proves those checks only, not overall project completeness.
- Progress describes observable actions, not private model reasoning.
- Stop at time/action limits, missing capabilities, missing approval or repeated lack of progress.

## Acceptance Scenarios

| Area | Required end-to-end evidence | Remaining acceptance work |
| --- | --- | --- |
| Voice conversation | Actual microphone input, no silence submissions, coherent follow-up and echo suppression | Real-device regression suite |
| Cross-app work | Fresh source-labelled excerpts, relevant links, correct target application | Test real apps; Accessibility is incomplete |
| Project goals | Read targets, scoped edits, diff and executable checks | Real editor/browser workflow tests |
| Secretary | Persisted reminder, restart, one delivery at intended local time | Restart and missed-reminder delivery audit |
| Travel | Current sourced forecast/traffic, correct destination and observation time | Provider/account/device acceptance |
| Machine awareness | Owner-authorized metrics and installed-app inventory | Verify completeness and refresh on supported OS |
| Documents/design | Created file or verified remote artifact | Real account authorization and connector tests |

## Delivery Sequence

1. Harden execution and evidence reporting without broadening permissions.
2. Audit persistent reminders and background-task lifecycle separately.
3. Add goal orchestration across registered research/application tools with bounded replanning.
4. Exercise real speech-to-goal-to-artifact scenarios for each connector.
5. Release only verified capabilities; expose unavailable capabilities honestly.

This contract is an implementation target, not a certification that all areas
already work. General cross-application autonomy remains incomplete.

## Implemented Bounded Goal Path

Work-mode commands explicitly containing `ทำให้เสร็จ`, `ทำจนเสร็จ`,
`จัดการให้ครบ`, or `ทำตามเป้าหมาย` can enter generic tool orchestration.
Project coding requests continue to use the scoped Project Agent.
Generic runs have at most three rounds, twelve actions and ninety seconds.
Each round sees prior execution evidence; duplicate actions, failed/unverified
results and empty plans stop the loop. Tool registration and existing permission
policy still apply. Empty plans never certify goal completion. The final report
is review-required until task-specific objective verification exists.

Reminders persist on disk with atomic replacement. Startup checks pending due
items and late delivery states actual elapsed minutes. Delivery requires NIVA
to be running again; the application cannot speak while the computer is off.
Crash-safe exactly-once audible delivery is not guaranteed.
