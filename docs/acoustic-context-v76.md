# Acoustic Context and Owner Replay (v76)

## Implemented

- Capture keeps 800 ms pre-roll and waits 1.1 seconds after short speech,
  1.5 seconds after longer speech, or 600 ms for a detected wake-only preview.
- Quality checks use captured PCM before backend normalization or gain. They
  report quiet speech, clipping and possible missing onset/ending using VAD
  boundaries. Boundary proximity is a warning, not proof a syllable was lost.
  Severe clipping requests repetition and cannot auto-submit a tool command.
- Existing Qwen transcription remains primary. Thai secondary review runs only
  for selected critical utterances. It compares actions, negation, numbers and
  explicit target/name fields, not polite fillers. It decodes the bounded clip;
  it does not claim word-level acoustic alignment. Thai-only review never vetoes
  English spelling. Unchecked multilingual input is not certified accurate.
- Owner-confirmed dictionary matches produce at most three suggestions and never
  rewrite the raw transcript. A match goes to the existing draft review flow;
  the owner must edit/confirm before sending. Nothing is added to ASR prompts.
- Local bounded heuristics observe relative energy, pauses and coarse pitch
  contour. These are NOT a trained Thai emotion classifier. Loudness, pauses,
  lexical tones and AGC cannot establish anger, sadness, sarcasm or identity.
  The answer model receives descriptive cues to adjust warmth/pacing alongside
  the user's words. Intent, negation, destinations and approvals never change.
- Acoustic observations expire after 60 seconds, are single-use and bound to
  the exact transcript. No durable mood profile, waveform or new model is stored.
  If text-cloud mode is enabled, these small textual cues accompany that turn;
  the audio remains local. Diagnostics omit pitch/delivery cues and transcripts.

## Real Recordings Needed

Attach short Voice Memos recordings to the chat with the intended text. Record
quiet, music-playing, distant, Thai-English, numbers, negation and interruption
conditions separately. Include silence/music-only controls with empty references.
Avoid private names, account numbers or other sensitive information in samples.
Voice Memos does not test NIVA's actual WebRTC processing path by itself.

Convert samples to mono PCM16 WAV (16 kHz preferred) for the local replay runner.
Do not replace a missing recording with synthesized audio and call it owner QA.
Create a labelled manifest next to the clips:

```json
[
  {"wav":"quiet.wav","condition":"quiet","expected":"นีว่า อย่าปิดเพลง"},
  {"wav":"numbers.wav","condition":"numbers","expected":"ตั้งเตือน 15:30"},
  {"wav":"music-only.wav","condition":"music","expected":""}
]
```

From backend, with local voice policy enabled:

```sh
.venv/bin/python -m app.voice.benchmark owner-cases.json
```

This transcribes sequentially without executing commands. It reports character
error rate, exact matches, heuristic critical-field errors, silence false accepts,
median/p95 latency and per-condition summaries. Cold loading is included. Audio
is not copied or saved. References are user labels, not model-generated truth.

## Echo Cancellation Evidence

The browser now reads back echo cancellation, suppression and gain settings.
`echoCancellationReported` means the browser reports a setting; acoustic
verification remains `not_tested`, even when that setting is true.

The authenticated `/runtime/voice/echo-evaluate` endpoint accepts base64 PCM16 WAV
fields `raw_wav`, `processed_wav`, `reference_wav`, plus `approved: true` and
`far_end_only: true`. Use controlled, matched recordings of speaker playback
before and after the actual capture processing, without anyone speaking near
the mic. Do not turn speakers up beyond comfortable levels. It measures aligned
reference leakage and estimated reduction, not just a checkbox state. Separate
recording takes, AGC, geometry or volume changes can invalidate comparison.
Near-end speech preservation and double-talk need separate labelled recordings.
This diagnostic deliberately does not certify AEC from a replay score alone.

No physical-microphone, loudspeaker, far-field or Thai-emotion accuracy result
has been established in this release. Synthetic tests verify software behavior,
not real room performance. Hardware tests remain pending owner recordings.
