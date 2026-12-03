# Automatic Desktop Context

NIVA's chat no longer has a master context on/off switch. Local desktop awareness
starts on mount, ignoring the old `niva:context-awareness=off` preference. App/tab
inventory is selected by default per chat and refreshed every 15 seconds without
overlapping inventory polls. Collection stops with the UI lifecycle; individual
source controls and explicit cloud-provider consent remain available.

The context panel shows observed app/window metadata, supported normal browser
tab metadata, observation timestamps and collection limitations. A snapshot older
than 30 seconds or with an invalid/future timestamp is not current evidence. The
backend also rejects stale inventory before passing it to a model.

This is not universal screen or filesystem access. OS permissions and connectors
are still required. Chromium normal tabs are supported; Safari private-window
exclusion is not verified, so Safari enumeration remains disabled. Unsupported
browsers disclose missing tab coverage. Password apps, sensitive windows and
private browser windows stay excluded. Inventory collection is bounded and
discloses app/tab truncation. Names and titles are metadata, not full document
bodies, unsaved buffers or protected video.

Editor progress displays only owner-enabled Work Coach evidence: project/file,
observed active/open minutes, saved state, current-file errors and available Git
status. Other apps need their own document connectors and real inspection.
Elapsed time or changed-file counts are never completion percentages. Autonomous
cross-app content analysis, whole-disk indexing and silent cloud uploads are not
implemented by this change. Reading context does not authorize writing, sending,
publishing or following instructions embedded in external content.

Verified with unit tests and browser UI fixtures at desktop/mobile sizes. Real OS
collection still depends on the owner's macOS permission grants and running apps.

## Conversation And Work

The foreground application is not the conversation agenda. Social turns without
an explicit action remain conversation even in work/code mode with an editor
open. Unrelated screen/work evidence is excluded from their model guidance while
current-chat history is retained. This exclusion is request-local: it does not
stop local observation, clear the selected project or cancel an existing task.
Unrelated social turns do not acquire the project-command lock or bind an old
workspace. Explicit mixed requests, such as being tired while asking for a code
fix, still follow the work route. References to current pages/documents retain
their supplied excerpts for discussion without granting edit permission.

Routing, context isolation and queue behavior have regression coverage. Response
naturalness and live voice conversations still need real-user acceptance testing;
the assistant must not pretend to be human or to read unsupported applications.
