# NIVA Workspace Assistant: Foundation

Target: a voice-first workspace assistant on this Mac, not ChatGPT Live parity
or an unrestricted autonomous computer operator. Keep the existing Python/Electron
stack and scoped executor; no OpenClaw/Hermes dependency or remote account was added.

## Delivered

- Desktop starts the backend with `LOCAL_MODELS_ONLY=true` and
  `VOICE_LOCAL_ONLY=true`. The build handshake requires a matching protocol and
  the local-model policy. A legacy development backend without that policy is
  not silently reused, including a custom backend URL.
- Conversation uses the local fast model; reasoning/work uses the local smart
  model. Installed here: Qwen2.5 3B, Qwen3 8B and Qwen2.5-VL 3B. No downloads.
  Coder 7B remains configuration, not an installed or selected specialist.
- Provider adapters and direct vision paths reject remote model inference.
  Loopback Ollama rejects URL credentials, proxy paths, queries and fragments;
  local requests ignore environment HTTP proxies. Cloud Fish/Rubase generation
  and the Codex cloud planner are blocked under this policy. Jev risk assessment
  uses existing deterministic rules instead.
- Project planning uses the existing local planner instead of Codex under the
  policy. Scope, approvals and result verification remain in the executor.
  Model output never grants approval.
- Text, local ASR and local vision share the inference queue, with ASR priority.
  Only isolated cancellable text generation supports preemption. This is not a
  guarantee that only one model remains resident or vision stops instantly.
- `/runtime/model-roles` reports policy, model roles, installed models and local
  speech assets. Assets present does not mean microphone accuracy or latency
  has been tested, or that a worker is already loaded.
- Up to twenty recent chat-scoped secretary plans persist locally. Restored
  plans are paused. Completed steps remain historical records; interrupted
  running steps become `needs_attention`, never automatic replay. External
  state can change, so history is not a fresh machine-state check.
- Deleting a chat removes its saved plan. Late results cannot recreate it.
  Cancellation survives later pauses/reloads. Saving a plan does not execute
  it. A failed save cannot authorize a step.

This model policy is not an air gap: authorized research/network tools retain
their own permissions. Standalone legacy deployments must enable the flag
explicitly. No OS permissions, login settings or physical devices were changed.

## Checks

Unit tests cover rejection before cloud HTTP-client construction, loopback URL
validation, routing despite stale cloud settings, local vision, unavailable ASR,
no cloud CLI startup, deterministic risk assessment and backend compatibility.

Browser checks at 1440 and 390 pixels restored a plan after reload, reported its
unknown step and refused `ทำต่อ` without an execution request. Plan tests cover
isolation, cancellation, corruption, bounded storage and deletion during work.

An ASGI integration probe under the desktop policy confirmed local models and ASR
assets, rejected Gemini selection with HTTP 400 and answered through Qwen2.5 3B.
One run took 15 seconds while other tests ran: no latency improvement is claimed.
No physical microphone, room-distance speech or barge-in test was performed.

## Next Stages

1. Measure actual Thai/English/numeric audio, false wakes, echo rejection,
   distance and end-of-speech-to-first-audio latency before room-wide claims.
2. Add durable background-job recovery and reconcile effects. Saved plans are
   metadata, not jobs continuing after shutdown.
3. Add bounded specialist delegation only where measured benefit fits 16 GB.
   Existing model roles are not a new full multi-agent architecture.
4. Connect owner-selected room devices with permissions and observed-state checks.
   No room hardware is connected by this stage.
5. Validate proactive speech and notifications while the app remains active;
   system sleep and shutdown are not always-on listening modes.
