# NIVA Conversation Runtime

NIVA owns conversation orchestration; it does not connect to GPT-Live or Realtime.
The mistaken GPT-Live SDP broker, frontend connection, and settings were removed.
Existing configured ASR, reasoning/tool workers, and system/browser TTS remain
separate components. This is not a new end-to-end native audio model.

## Independent paths

- The microphone continues capturing while the agent executes a task.
- Accepted spoken commands enter an ordered work queue instead of disappearing
  when the previous command is busy. At most three wait; a visible status reports
  overflow. Waiting commands expire after 30 seconds instead of executing stale
  instructions much later.
- Chat switches and microphone stop clear pending commands. Already-running tools
  are not cancelled by a playback interruption; existing execution cancellation
  and permissions still apply.
- Each command has an ID; a repeated event cannot execute twice. Chat ID and
  conversation generation prevent cross-chat work.

## Spoken interruption

Enable **พูดแทรก (ใช้หูฟัง)** in chat settings for the current app session. This
keeps microphone capture active during TTS and sends bounded interruption probes
through the existing ASR/VAD/overlap checks. It introduces no new external service
or account. Existing ASR provider/data-sharing configuration still applies.

Say NIVA's name, optionally followed by a new command, or say **หยุดพูด**.
Only accepted speech with verified VAD, verified no-overlap, current microphone
and playback generation, and no recent-TTS echo may stop playback. A new addressed
command then enters the normal worker. Acoustic energy alone never starts work.
No transcription or uncertain interruption is posted to chat or spoken back.

Use headphones: browser echo cancellation does not guarantee cancellation of
macOS-native TTS captured by a loudspeaker. This mode is off by default and is not
owner voice identification or source separation. Speaking over loud media or
another speaker can still be rejected. There is no guarantee of immediate barge-in:
the existing ASR latency still applies. The microphone button remains available.

## Remaining work

Real recorded Thai/English/numeric benchmarks, a low-latency streaming speech
engine, playback-reference acoustic echo cancellation, and a genuine speaker
verification/separation model are still needed for consistently natural full
duplex. The present system must not be described as equivalent to ChatGPT Live
or as having solved overlapping speech. API model configuration elsewhere in NIVA
was not deleted or forced offline.
