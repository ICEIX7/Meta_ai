# Task Context Sources

Each approved request receives a bounded `task_bundle` containing the current
chat/task ID and source references: inspected browser page, resolved Editor Bridge
buffer, and fresh Work Coach activity where available. It is rebuilt per request;
there is no shared mutable cross-chat context cache.

For contextual/project requests with both a page and an editor snapshot, the UI
offers a per-chat link checkbox. The separate provider-sharing confirmation
still applies. The link relates the page to the editor for this request only,
not a guarantee of relevance, permission to edit, or permission to publish.

The conversational prompt can compare supplied page excerpts and code. Metadata
is labelled as metadata; it cannot establish page contents, whole-project coverage
or objective completion. Editing still uses existing workspace permissions,
checkpoint, and execution checks. Existing project command locking is retained.

## Source Panel

Open **บริบทและงาน**. Each chat has separate in-memory source checkboxes for
foreground metadata, browser excerpts, shared editor buffers, Work Coach activity
and app/tab metadata. Detach sources by clearing their checkboxes. Preferences
reset on app reload. The backend applies exclusions before assembling model context.

Select a macOS document app (TextEdit, Notes, Pages, Numbers, Keynote, Preview)
to read a bounded excerpt from its front window via Accessibility, without
activating it. Only text areas/static text are considered, not secure fields.
Permissions, actual app exposure and document layout affect coverage. Unsupported
apps or missing text are not represented as successfully read documents. Excerpts
expire after 30 seconds before context assembly. No document body cache is created.

## Background Tasks

Enable **ส่งคำสั่งถัดไปเป็นงานเบื้องหลัง**, then send a command. Existing
provider/source consent still applies. Status, progress, replies and cancellation
are available in the panel. Up to eight active jobs are admitted, one per chat.
Jobs time out after ten minutes, including queue time. Results are bounded, in
memory only, retained up to one hour with at most 32 records. Restart loses jobs.

Independent non-project jobs run concurrently. Project commands, project selection
and approval execution share a write-safety queue. Each chat has its own explicitly
approved project binding, persisted separately by chat ID. New chats start without
a project. Changing or clearing one chat does not change another chat or global
tool roots. Execution validates the exact chat binding before entering the project.
Legacy global selection remains for older callers. Pending approvals and unsuccessful checks require
attention, not success claims. Cancellation first marks a job as stopping, blocks
new effects through its run scope and retains its slot until cleanup finishes.
Cancellation does not undo effects already committed.

## Platform Limits

- Arbitrary application contents and all background-tab bodies are not universally readable.
- Relevance is owner-selected and compared using evidence, not semantically guaranteed.
- Project writes queue rather than use independent Git worktrees.
- Jobs are not crash-durable and do not survive backend restarts.
- Native app access and actual VS Code/browser/provider behavior require acceptance
  testing on the owner's device; UI verification uses mocked data.

Owner sharing can be disabled; ephemeral editor snapshots must be re-shared when
expired or invalidated. No autonomous publishing or unselected-app reading is enabled.
