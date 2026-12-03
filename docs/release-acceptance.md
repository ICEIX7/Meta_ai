# Release Acceptance

This is an evidence record, not a claim that every possible assistant task is supported.

## Verified In This Workspace

- Backend unit and contract checks: 593 passed, including local API authentication, request settings isolation, PKCE state/replay, token refresh serialization, Canva approval and job-result verification. Pending owner approval is not verified as completed work.
- Frontend tests: 33 passed, including bounded Canva job polling, cancellation, voice policy and backend-port selection.
- Desktop tests: 37 passed, including packaged runtime updates preserving owner credentials/memory.
- Editor tests: 2 passed. Real loopback HTTP/editor-file safety test: 1 passed using temporary files and the API security middleware.
- Frontend lint, TypeScript and production build passed.
- Production UI checked in Chromium using mocked backend responses: Canva connection disabled without credentials; reviewer consent defaults off and stays off when rejected; settings fit a 1280-pixel desktop viewport.
- Local macOS app produced with an ad-hoc signature and verified using codesign. Backend package contents checked not to contain .env, owner tokens or databases.
- Packaged backend booted over real loopback HTTP in a temporary runtime using the existing test Python environment; health, token-protected model access and Canva status passed. This does not certify first-time dependency installation on a clean Mac.

## Task Context Update — 2026-10-15

- Backend checks: 660 passed. Task admission, independent context copies,
  cancellation, bounded timeout, HTTP task flow and source exclusion are covered.
- Frontend checks: 42 passed; Desktop checks: 47 passed. TypeScript, lint and build passed.
- Chrome with mocked providers/bridges: linked browser/editor/document sources,
  background admission and cancellation passed without page errors. Desktop/mobile
  source panel screenshots had no horizontal overflow. No real account or mic used.
- Local app: `desktop/niva-desktop/dist/NIVA-1792068210438.app`, ad-hoc signing;
  protocol `2026-10-15-task-context-v13` rejects stale backend compatibility.
- Source selection is per chat for the app session, not disk-persisted document content.
  Jobs are in-memory and do not survive restart. Project writes queue for safety.
- Actual native app Accessibility output and live model relevance are not certified
  by mocked UI tests. Unsupported app bodies remain unavailable rather than guessed.

## Owner Actions Still Required

Latest chat-isolation hardening: backend 665 checks and frontend 43 checks passed,
plus one real loopback Editor Bridge test using temporary files. Lint and build
passed. Chrome with mocked bridges verified delayed document results are discarded
after changing chats, two chats retain independent projects, and no old command
was dispatched. Cancellation tests hold a cleanup barrier to verify the stopping
job retains its slot and cancelled scope rejects new effects. This does not prove
that an already committed external effect can be undone.

Latest local app: `desktop/niva-desktop/dist/NIVA-1792069946260.app`;
protocol `2026-10-15-chat-workspace-v14`, ad-hoc signature, not notarized.

- Create/configure the owner's Canva developer integration, set its credentials locally and approve the OAuth connection. No Canva account was authorized and no credits were consumed in these tests.
- Confirm that the Canva account/integration is eligible for the preview generation API before enabling it. Arbitrary editing of existing design elements is not implemented.
- Check microphone, TTS echo, camera and actual browser/editor behavior on the intended device. Automated or synthetic tests cannot certify real speech recognition.
- Provide Apple Developer signing/notarization configuration before distributing as a trusted public macOS release. The local bundle still requires uv/Python dependencies and inference providers/models.
- Run CI on GitHub after a user-approved push. Local CI-equivalent checks do not prove a hosted run passed.

## Code Boundaries

- API credential auth and request-local settings do not defend against malware running as the same OS user.
- Large legacy chat/runtime modules still need gradual extraction; moving methods without reducing coupling is not considered architectural completion.
- A registered connector, configured API key, accepted asynchronous job or passed build is not proof that the owner's objective is complete.
