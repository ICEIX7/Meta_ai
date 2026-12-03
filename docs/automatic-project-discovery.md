# Automatic Project Association

NIVA attempts local association every fresh foreground observation and rechecks
before using project context for a command. A resolved association binds only
the current chat's read context, not global executing tools or write approval.
Existing cloud context consent, project locks, revision checks and write approval
still apply. Casual conversation does not automatically become a coding task.

## Sources

- Paired editor: fresh workspace metadata must match the foreground editor title.
  The bridge can bootstrap this without a previously selected project. Actual
  buffers still require explicit sharing. Bridge metadata expires after 12 seconds.
- Terminal/iTerm2: selected session TTY -> owning processes -> their cwd, using
  bounded OS metadata requests, never parsing/executing terminal output.
- Local documents/editors: Accessibility AXDocument `file://` path, when exposed
  by the application and OS permissions. Unknown app bodies are not searched for paths.
- Localhost browser: listening process cwd for the active localhost TCP port.
- Repository website: foreground GitHub/GitLab/Bitbucket repo identity compared
  with `remote.origin.url` of up to 12 known local projects. No network Git fetch,
  clone, whole-disk scan or arbitrary page-body path matching is performed.
- Recent/window title: confirmation candidate only, never sufficient on its own.

Paths must exist, avoid sensitive/generated directories, and have a nearby Git
or supported manifest marker. Search climbs at most eight parents and prefers
the nearest Git root over nested package manifests. Symlinks are resolved before
safety checks. Conflicting roots return ambiguity without a new automatic binding.
Old bindings are not used as automatic evidence on a command with no resolved source.
A manual recovery menu remains when no connector exposes a verifiable path.

## Follow Open Work

Automatic associations are now ephemeral per-chat read scopes, not persisted selections. A genuine foreground observation with a verified local root attaches the work automatically. Stable native window IDs or normal-browser window/tab IDs, together with fresh inventory coverage, keep that work available when the user switches to NIVA. Focusing unrelated work does not silently substitute the old code project for that new document.

Two distinct complete inventory observations that no longer contain the source app/window/tab detach the automatic scope. Duplicate copies of a single observation do not count twice. Window/tab lists now explicitly disclose completeness; permission errors and truncated/redacted window coverage are not interpreted as closure. When the connector cannot verify continued presence, the read scope expires after 90 seconds rather than restoring an old sticky chat selection. Disabling foreground sharing clears the automatic scope. If window identity is unavailable, exact-title presence can maintain a known scope, but disappearance of a title alone does not prove closure; app exit, no windows, or expiry is needed.

The observer polls foreground metadata about every 5 seconds and inventory about every 15 seconds, so detachment is not instantaneous. Opening another verifiable work context switches the automatic read target. Old/out-of-order observation responses cannot overwrite a newer automatic target. The live current root can participate in repository identity comparisons without being persisted to a recent-project list.

Automatic synchronization does not rebind global executing tools, cancel running jobs, undo changes, or grant write/publish/delete approval. A command validates its current per-chat target before tool execution, and existing project locks continue to serialize actual execution. Already-started work must be stopped explicitly; changing the observed foreground is not authorization to retarget it. Explicitly naming a project remains a separate owner-requested recovery path.

This is not unrestricted access to every application: the app must expose a verifiable local path, a supported browser target, or paired editor metadata. A generic document stays document context rather than being assigned an invented repository. Remote workspaces, unsupported apps, closed folders within an unchanged window, and connectors without stable IDs may require more integration; missing permissions are reported as unavailable, not successful association.

## Limits

This does not cover every program. Apps that do not expose document paths need
a connector. Remote VS Code/SSH/container paths are not assumed to exist locally.
Firefox, Safari private-window restrictions, nonstandard repo hosting, GitLab
nested groups, multiple worktrees/remotes and terminals lacking a TTY may require
manual confirmation or additional adapters. A generic web article has no inherent
local project association; semantic relevance is not filesystem authority.

Workspace binding does not mean all source was read, tests passed or progress was
measured. Those claims require project inspection and actual tool/check evidence.
