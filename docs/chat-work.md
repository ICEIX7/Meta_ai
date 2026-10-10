# Chat and Work

> Superseded by [Unified contextual NIVA](context-awareness.md). The mode picker described below has been removed. Legacy backend clients remain supported; these notes describe the earlier interface.

Choose Chat or Work in the composer.

- Chat: ordinary conversation and general tools. The composer does not attach the selected project to these requests.
- Work: choose a local project folder. Requests use project indexing, architecture, dependencies, relevant source excerpts and repository inspection.
- Existing saved Code selections migrate to Work. The backend still accepts legacy code clients.

## Editing and continuing

In Work, give a concrete objective such as adding validation to a particular form. Work starts an execute session (or upgrades an existing plan session), without granting autopilot approval. The agent reads targets, proposes changes, requests write approval, and checks results within its action/time limits.

Requests containing `ทำต่อ`, `ทำงานต่อ`, `ลงมือ`, or `continue` can resume the agent using the selected project's saved session. Specify the intended next step when multiple tasks are in progress. Sessions, previous actions, changed files and checks remain associated with that project. Reaching a budget or approval boundary stops execution; it is not reported as success.

Existing-file edits require inspection first. The agent reports only evidence from tool results; it must have checks and a diff after its last write to report verified execution. Tests passing alone do not establish that the full objective is complete.

Work is not unrestricted access: selecting a folder does not approve publishing, deleting arbitrary files, accessing secrets or running arbitrary shell commands. Review approval details before accepting.

## Verification scope

Routing and existing agent unit tests are automated. Real model planning quality and each repository's test environment still need an end-to-end trial. New or unfamiliar frameworks may need project-specific check commands; do not assume universal language support means every build tool is installed.
