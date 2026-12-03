# Hermes Planning Bridge (v75)

NIVA uses official NousResearch Hermes Agent v0.22.5, pinned to
`bf0203a794a07aac3ff764972ab9087baa4e4f4e`, for bounded goal planning.
This is a planner integration, not unrestricted Hermes computer control.

Request a goal with `ใช้ Hermes ...` or an existing Work-mode completion request.
Ordinary chat, speech recognition and speech synthesis do not start Hermes.
Coding tasks retain their specialist route. Hermes returns registered NIVA actions;
NIVA executes them through its existing permissions, approvals and verification.
At most three planning rounds and twelve actions run within the goal deadline.
Empty plans and successful individual steps never prove whole-objective completion.

Hermes has no native tools, owner credentials, persistent memory, context files,
background review or automatic fallback model. Its temporary process contacts only
an authenticated loopback relay. The relay calls the existing policy-selected NIVA
provider directly, without automatic provider fallback. No new local model is loaded.
The Python audit guard is defense in depth, not a complete OS filesystem sandbox.
Keep the pinned Hermes checkout trusted; it runs with the user's process privileges.

Local installation lives in ignored `backend/data/hermes/source` and
`backend/data/hermes/venv`. Reproduce dependencies using Hermes' frozen lockfile:

```sh
UV_PROJECT_ENVIRONMENT="$PWD/backend/data/hermes/venv" uv sync --project backend/data/hermes/source --frozen --no-dev
```

The ignored `backend/local-hermes.json` contains enabled, absolute python/source
paths and revision, never provider keys. The desktop package copies this manifest,
not the external environment or source. Those paths must remain present on this Mac.
`/runtime/model-roles` reports orchestration assets; configured is not proof of
live cloud availability. Free provider quotas can still expire or rate-limit.

Hermes skill learning and cross-session memory are not enabled by this bridge.
NIVA remains responsible for its own memory and execution receipts.
