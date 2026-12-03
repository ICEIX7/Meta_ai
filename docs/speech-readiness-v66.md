# Speech Readiness and Partial Drafts (v66)

## Fixed

- The development environment enables the installed dual ASR and small MLX ASR.
  No model is loaded solely by enabling the configuration.
- Packaged runtime preparation copies local-dual-asr.json and
  local-native-audio.json alongside the existing voice and Whisper manifests.
- Desktop checks authenticated speech readiness before reusing a compatible
  backend; installed local speech assets cannot silently become disabled there.
- Runtime-failure order is Qwen3 ASR 1.7B, Qwen3 ASR 0.6B, then Whisper.
  Failed pair workers close before small Qwen loads. All ASR workers close before
  Whisper loads. A primary disagreement is not silently overridden by fallback.
- Short utterances wait 0.8 seconds of silence instead of 1.1. A provisional
  wake-only phrase can shorten the wait to 0.5; longer speech retains 1.5.
- A warm Qwen worker uses the installed library's native streaming state for
  partial drafts. The browser sends growing PCM snapshots every 1.6 seconds;
  the worker feeds only new samples into a bounded 15-second window. Partial
  decode uses a 96-token budget, low-priority queue admission and a 4-second
  deadline. It never loads a cold model or invokes a separate preview model.
- Drafts cannot dispatch commands, arm the wake window or become final text.
  Final speech still passes VAD, overlap and normal confirmation checks.
  Client epochs prevent late results from affecting another turn or chat.
- Repeated wake words, including the owner's typed repetition of "นี่ว่า", are
  acknowledged as wake-only rather than submitted as a task. Qwen and Whisper
  receive a bounded vocabulary hint for NIVA's name, not an instruction to invent it.
- Diagnostic scores are explicitly quality scores, not calibrated probabilities.
  Model roles expose missing word confidence and acoustic-wake readiness honestly.

## Remaining Limits

This is not a trained acoustic wake-word detector. The owner supplied typed words
but no audio recordings, so acoustic wake detection cannot be trained or validated
from that reply. Wake decisions still require the final recognized text.

The first utterance after idle unload waits for model loading and does not have
partial drafts until a Qwen worker is warm. Partial text can be revised or absent
while the decoder updates its hypothesis. This does not certify live microphone
accuracy, speaker identity, perfect noise cancellation or word-level confidence.

## Verification Notes

The running development backend reports pair, small ASR and Whisper assets ready
with remote audio disabled. A synthetic file was transcribed by Qwen3 ASR 1.7B
and returned an actual streaming draft. Browser audio simulation verifies that
partial text appears before final transcription and never dispatches a command.
The same flow passes desktop and mobile viewports.

ChatPanel's full-file lint still flags a pre-existing mutation of the completed
execution result in the command executor. No unrelated executor refactor was made
for this speech change; the production build and regression tests pass.
