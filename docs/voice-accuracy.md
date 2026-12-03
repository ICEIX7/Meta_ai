# Voice accuracy pipeline

The microphone sends native-rate PCM16 WAV without frontend gain or box-filter
downsampling. Backend preparation validates duration/channels/rate, removes DC,
and resamples to 16 kHz with scipy's anti-aliased polyphase filter. Silero speech
and pyannote overlap gates run before amplification or cloud transcription.

For verified single-speaker audio, retain 250 ms before and 350 ms after detected
speech. Apply bounded loudness gain (maximum 4x, peak <=0.9) only for recognition.
This is not speaker separation and cannot repair clipping or missing microphone
audio. No recording is saved by the preparation path.

`asr_accuracy_mode=true` (default) runs configured Typhoon and installed Whisper
concurrently when both are available. Local secondary inference has an 8-second
budget (`asr_secondary_timeout_seconds`). A timeout cancels its subprocess and
retains the available provider; it does not claim cross-check completion. No
additional cloud provider or credentials are introduced. Without a configured
cloud provider, the existing local fallback still works alone.

Candidate selection no longer prefers longer text. It checks supported script
quality, relative agreement, then deterministic provider preference. Text shape
and model agreement are not proof of acoustic correctness. Conflicting numeric
values, opposite negation in the same language, or drastically divergent text
request a spoken repeat rather than executing a guessed command. Ordinary
spelling differences do not force manual correction. Explicit owner-confirmed
music spelling remains separately labelled; otherwise raw words are preserved.

The interpretation prompts keep names/numbers/negation intact, prioritize the
latest complete sentence and ask a focused clarification when meaning would
change an action. They do not infer acoustic certainty from conversation history.

Validation includes anti-aliasing, bounded gain, invalid input, silence gates,
parallel provider startup, secondary cancellation, numbers/negation conflicts,
and an actual local Whisper run on synthesized English (6.71 seconds cold on
this machine). This is not a Thai microphone accuracy benchmark. Owner-labelled
real recordings are still needed to measure character/word error rate in the
owner's room; no numeric recognition accuracy is claimed.
