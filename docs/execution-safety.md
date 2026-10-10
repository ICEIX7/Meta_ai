# NIVA execution safety and editor integration

## Implemented

- Streaming runs carry cancellation and workspace identity into the dispatcher.
- Cancelling a stream cleans up child tasks; coding subprocesses use their own process group and are killed on timeout/cancellation.
- Browser runs carry execution IDs, block duplicate mutation payloads, and terminate pending AppleScript children on stop. Already-completed effects cannot be undone by cancellation.
- Owner-tab mutations require a pinned Chromium window ID, tab ID and URL digest. A changed foreground target is rejected. Global browser keystrokes are disabled. Safari remains read-only for these pinned actions.
- SQLite effect receipts retain hashes and state, not command contents. Uncertain mutations are not automatically retried. Test/check scripts also are not automatically retried because they may have side effects.
- Writes require an inspected/previewed content digest. Owner changes and known unsaved editor buffers block disk edits. Rollback also checks for subsequent owner changes.
- Project indexing skips files resolving outside the workspace; relative JavaScript/TypeScript import resolution normalizes parent paths.
- Routing evaluation reports measured latency and failures. It is explicitly not an end-to-end capability score.

## Pair VS Code

The optional extension is in `desktop/niva-editor`. Build an installable local VSIX with `npm run package`; install it with VS Code's Install from VSIX command. The local bridge was installed in VS Code during this setup; activation/pairing still requires the owner.

1. Select the same project folder in NIVA and VS Code.
2. Start the updated NIVA backend. It creates `backend/data/editor-token` automatically; `.venv/bin/python -m app.editor.service` remains available for manual setup. Keep this token private.
3. Open the project in VS Code; reload the window after first installation if the NIVA commands have not appeared. An extension development host is optional, not required.
4. Run `NIVA: Pair From Token File` in the command palette and select `backend/data/editor-token`. This stores the token in VS Code SecretStorage without displaying it. If NIVA Desktop selected a different local port, its adjacent `editor-connection.json` supplies the actual endpoint. Manual pairing remains available with `NIVA: Pair Local Backend` and the `niva.backendUrl` setting.
5. Run `NIVA: Share Current Editor`. This explicitly shares the current buffer for two minutes, including unsaved code, cursor, selection, symbols, references, definitions, hover/type information and diagnostics when language providers support them.
6. Approve context sharing separately when sending a NIVA command. The selected model or configured fallbacks may be external providers. Buffers are not persisted by the editor bridge.

Changes, saves and active-editor changes invalidate the shared snapshot. Re-share after a change. Out-of-order older document versions are rejected. If the bridge disconnects while a dirty file was reported, save and re-share before permitting disk edits.

The bridge sends a content-free authenticated heartbeat every 3 seconds. After 12 seconds without a heartbeat, shared context becomes unavailable and disk edits are blocked while the editor connection is uncertain. A late heartbeat does not revive the old snapshot: explicitly share again. Closing the document or changing its selection also invalidates context. Backend lifecycle cleanup releases expired snapshot references once a second. Concurrent editor API operations are serialized with a reentrant lock.

Language evidence depends on installed VS Code language extensions. Unsupported providers return empty results; NIVA must not invent missing type/reference information. Provider commands follow the [VS Code command API](https://code.visualstudio.com/api/references/commands).

## Acceptance Checks

Automated regressions cover receipt replay, cancellation/disconnection, workspace mismatches, editor authentication/invalidation, owner-file conflicts, import resolution and external symlink exclusion.

Physical-device acceptance is still required; no live recording or owner browsing is performed automatically:

| Scenario | Measure | Status |
| --- | --- | --- |
| Silent room / fan / music, 10 minutes each | Unexpected transcriptions and auto-sends; target zero | Not run on physical microphone |
| Thai / English / numbers | Transcript errors and correct command routing | Not run on physical microphone |
| Switch browser tab before approving click | No click on either unintended tab | Requires desktop acceptance |
| Stop during a long command | No subsequent effects; child process stopped | Real subprocess cancellation checked; live desktop pending |
| Edit/save/switch VS Code while NIVA works | Snapshot rejected; owner edits preserved | Synthetic checks; live extension pending |
| Approved code change | Inspect diff and actual test output | Per-project acceptance required |

Real loopback HTTP acceptance passed: authenticated session creation, unsaved-buffer write rejection, save/invalidation, a successful atomic write and rejection of a subsequent owner-file conflict. This used a temporary fixture project and an actual `127.0.0.1` HTTP listener, not the owner's project or a live VS Code UI. Run it explicitly with `NIVA_LIVE_LOOPBACK_TEST=1 backend/.venv/bin/pytest -q --asyncio-mode=auto backend/tests/integration/test_editor_loopback.py`.

## Remaining Limits

- Writes stage and fsync content, recheck the digest and editor state, then atomically replace the file while preserving permissions. Hash checks are optimistic concurrency, not a filesystem lock shared with every external editor; a very small final check/replace race remains.
- LSP does not provide complete whole-program understanding for every language. Static dependency graphs are partial, especially dynamic imports.
- Browser cancellation cannot reverse a submitted form or other completed external effect. Receipts prevent blind replay rather than guaranteeing exactly-once delivery on external websites.
- Browser/native-app effect receipts and cancelled-run markers persist as hashes in the desktop user-data directory. In-memory browser contexts are bounded; receipts survive eviction and restart. Backend receipts are durable too. Streamed native-app actions share cancellation; non-streaming calls cannot receive a stream cancellation ID. Completed external effects are not reversible.
- Project scripts execute with the current process's permissions. Approval is required; this is not a hardened OS sandbox.
- Editor reconnects establish authenticated fresh sessions, invalidate old snapshots and reset document version tracking without losing dirty-file guards. Old-session requests are rejected. Updates are serialized by the extension. One active editor connection is supported per backend; separate editor windows must explicitly re-share rather than silently overwrite each other's context.

## Approval Binding

Approval items created during a run retain its project and editor snapshot. Switching projects before approval returns a conflict without executing the action. A changed/expired shared editor also blocks file mutation. Approval decisions are one-time; failed or uncertain effects require a fresh inspected plan, not a blind retry.
