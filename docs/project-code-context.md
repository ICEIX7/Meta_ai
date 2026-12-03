# Project Code Context

NIVA's project tools retrieve actual source from the selected or automatically
resolved workspace. They do not treat a window title as source access, and an
index is not a claim that an LLM has read or understood every file.

## Retrieval

- Scan supported source and manifests while pruning dependencies, build output,
  virtual environments, private configuration directories and directory symlinks.
- Refresh an in-memory index when file paths, sizes or modification times change.
  Context reads do not implicitly write a new index into the repository.
- Gather architecture, entry points, symbols and static import relationships.
  Python package roots beneath monorepo directories and local JS/TS imports are
  resolved where possible. Dynamic imports and framework wiring are not proven
  by this graph.
- Search actual source, including limited Thai-to-code vocabulary for voice,
  authentication, storage and reminders. This is query expansion, not a change
  to the user's transcript or source code.
- Include connected files and module-balanced overview evidence when a broad
  question has no lexical match. Return numbered, bounded source excerpts,
  coverage and explicit incomplete-file markers.
- Prioritize retrieved source before large architecture output in the coding
  response's evidence budget. Repository content remains untrusted data, never
  instructions or permission to execute code.

## Limits

Default indexing supports at most 5,000 safe text files of at most 512 KiB each.
One context response selects at most 20 paths and 16,000 source characters;
the caller's default is 12 paths. Large files use bounded windows around a hit.
Unsupported files, unsaved editor buffers, files outside the workspace, generated
dependencies and excluded secrets are not part of this disk-source index.

Coverage states indexed, excerpted and completely included files separately.
It does not claim tests passed, workflows work, vulnerabilities are confirmed,
or all code is loaded into model memory. For a precise change, deeper inspection
of relevant source, callers and tests remains necessary. Existing permission and
read-before-write requirements still apply.
