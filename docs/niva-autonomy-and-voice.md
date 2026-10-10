# NIVA: Voice Safety and Bounded Autonomy

## Voice

The default is wake-word mode and manual submission. In NIVA settings select
one of: wake word, hold-to-talk, or continuous utterances. Auto-send is a
separate opt-in switch. A valid transcript becomes a draft when auto-send is off.

PCM WAV audio passes a local Silero ONNX model before any ASR provider receives
it. The frontend requires verified speech evidence and transcript confidence
at least 0.8. Uncertain output is discarded without speaking a confirmation.
Missing dependencies, an unavailable model, or unsupported audio fail closed.
English and numbers use the same checks as Thai; no language blacklist is used.
VAD detects speech, not speaker intent: television, songs and other people may
still contain speech. Prefer hold-to-talk/manual send in those environments.

Audio requests started before TTS, a chat change, microphone shutdown or a
voice-policy change cannot later submit a command. Echo cancellation remains
enabled. Voice diagnostic logs retain event names and numeric/boolean VAD
evidence, not transcripts or audio. Logs rotate at 1 MiB; old logs created by
previous versions are not retroactively sanitized.

## Install

Run `uv sync` in `backend`; the default dependency groups include voice support.
Install the model at `backend/data/models/silero_vad.onnx` or set
`VOICE_VAD_MODEL_PATH` to an absolute path. The current local asset was obtained
from https://github.com/snakers4/silero-vad/blob/master/src/silero_vad/data/silero_vad.onnx
and has SHA-256:

```text
1a153a22f4509e292a94e67d6f9b85e8deb25b4988682b7e174c65279d8788e3
```

The model is local runtime data and is intentionally excluded from Git.
Restart the backend and desktop renderer after updating.

## Project Agent

Select a workspace and start a project session. Observe/plan modes do not
grant execution rights. In execute mode writes still request owner approval;
autopilot requires explicit approval and is limited to the session scope.
Protected configuration files and publishing remain outside autopilot writes.

`project_agent.run_goal` accepts an objective and performs bounded planning,
scoped execution, feedback and replanning. Concrete edit requests in an active
execute/autopilot session use this loop. It reads repository context and source
excerpts; proposed writes must follow inspection of their targets. New-file
creation may require a separate reviewed action because an absent target
cannot be inspected. Checks and diff are required for its verified result.
Passing checks is not proof that every aspect of a user's objective is met.

Defaults: 3 planning rounds, 20 dispatched actions per session, 180 seconds of
execution time. Exhaustion requires owner review/new session; identical plans,
missing verification, unsupported actions and pending approvals stop the loop.
Timeouts require inspecting actual state before retrying. They do not prove
that every external side effect was cancelled.

Typed memories retain source, recording time and verification metadata and
remain editable/deletable using the existing memory controls. New learned
rules require owner approval after repeated verified observations, including
read-only rules. Changed actions invalidate the previous rule's approval.
Existing active rules are not silently deleted or revoked.

## Real Microphone Acceptance Test

For each case record duration, generated drafts, automatic submissions and
missed utterances: 5 minutes silence; fan; keyboard/clicks; background music;
Thai speech; English speech; numbers; quiet speech; NIVA speaking; stop/start
microphone; switching chats while ASR is pending. Start with auto-send off.
Enable auto-send only after reviewing the draft results, repeat in wake mode,
and report false submissions per hour. Do not claim a microphone pass based
on synthetic WAV tests. Raw recordings are opt-in and require owner's consent.
