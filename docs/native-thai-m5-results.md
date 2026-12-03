# Native Thai Conversation Experiment

Superseded UI: the separate page was removed on 2026-10-20 at the owner's request.
See [unified voice](unified-voice.md) for the current main-chat integration and
the explicit distinction between fast command recognition, native conversation
and synthesized tool feedback. Measurements below remain historical evidence.

## Scope

Owner-approved separate NIVA mode, local Mac M5 / 16 GB only. Existing command
voice remains unchanged. Enter through the audio-lines button in the chat header.
The experiment records at an explicit microphone gesture, submits at the square
button or automatically after about one second of silence following speech
(20-second maximum, five-second no-speech exit), plays generated WAV audio, and retains two recent
conversation pairs in private temporary storage. Stop, reset and leaving the mode
end the session, kill/reap its owned worker process group and delete private audio.
The workers also unload after 120 seconds without another request. A new worker
starts a fresh history; memory does not silently persist across process restarts.

This mode has NO tools, project access, desktop actions or command router. Model
text cannot execute anything. There is no cloud provider or remote fallback.
Existing API pairing protects all endpoints. Silence/unverified VAD and detected
or unverified speaker overlap fail closed before loading the large model.
Overlap detection is NOT speaker identity verification or source separation.

## Native Path

Typhoon2 audio checkpoint `3bf1f90e3d85297fcc8773bac15eb152c60bd72d`:
raw waveform -> Whisper/BEATs encoders -> Q-Former/audio embeddings -> original
Llama backbone (MLX Q4, group 64) -> hidden states -> CTC speech units -> CodeHiFiGAN.
Text tokens/text output are internal semantic output of this model, not an ASR
transcript feeding an unrelated text model or a separate TTS synthesizer.
This is not GPT-4o's architecture or a claim of equivalent capabilities.

All four source shards are mmap-loaded with `weights_only=True`, hash verified,
and converted per tensor. Audio model runs in `.venv-native-thai` with pinned
Torch 2.11 / Transformers 4.45.2; its private MLX child runs in
`.venv-native-audio` with MLX 0.32.4 / MLX-LM 0.32.2. The two environments are
intentional: their Transformers versions are not interchangeable.
Source modifications are hash-pinned mechanical portability changes with
license preservation. There is no runtime download or arbitrary remote code.

## Measured Evidence

All inputs here were macOS Kanya synthesized Thai, NOT real microphone recordings.
Independent ASR was used after generation for QA only, never in the native path.

| Trial | Result | Generation time |
| --- | --- | ---: |
| Full reference Torch, arithmetic | ห้า | 22.35 s |
| Hybrid MLX, greeting | สวัสดีค่ะ ฉันชื่อ Niva ค่ะ | 22.46 s |
| Persistent hybrid, preference | นีว่า ชอบสีเขียว (wrong owner attribution) | 6.86 s |
| Next turn asks which color | สีเขียว | 7.17 s |
| Authenticated API, preference | ไอซ์ ชอบสีเขียว | 36.30 s |
| Authenticated API follow-up | สีเขียว | 128.67 s |
| Post-fix API, silence trimming / bounded response, preference | ไอซ์ ชอบสีเขียว | 7.42 s |
| Post-fix API follow-up | สีเขียว | 9.20 s |

The API trials ran alongside frontend builds and other active applications.
End-to-end API times were 51.87 s (including initial load/gating) and 128.98 s.
These are observed workload-dependent results, not a controlled latency benchmark
or evidence that caching always improves speed. Do NOT advertise seven-second
responses as a reliable upper bound, much less subsecond live interaction.

The post-fix trial ran after frontend building/browser QA finished. End-to-end
API times were 19.02 seconds including first initialization and 9.31 seconds for
the follow-up. Different concurrent load prevents attributing the entire speed
change to the patch. Reports/audio use `thai-native-api-trimmed-reply` prefixes.
Output RMS was 0.162 / 0.180 (duration 1.00 / 0.46 seconds), not silent audio.

Playback now uses a Web Audio context unlocked in the microphone gesture and
kept open while awaiting inference, not a newly-created HTML Audio element after
a long asynchronous request. A speaker button replays the last decoded answer.
Desktop/mobile browser QA verified decoding a real generated WAV, nonzero peak,
starting its AudioBufferSource, automatic end-of-speech submission and cancellation.
This is not a verified physical-speaker listening test. The system output settings
at inspection were volume 100 and unmuted; no system volume was changed.

Reports/audio: `backend/data/native-audio/thai-native-api-reply.wav/.json` and
`thai-native-api-reply-followup.wav/.json`; earlier hybrid artifacts use
`thai-memory-mlx-reply` and `thai-greeting-mlx-reply` prefixes.
The API test verified an unauthenticated request returns 401, two successful
audio responses with continuity, and worker termination/private-directory removal.

MLX measured peak allocation was about 5.5–5.7 GB; the separate Torch audio
process observed about 4.4 GB allocated / 5.7–6.2 GB driver memory. These scopes
overlap with unified memory and must NOT be added as a measured physical RAM
total. System pressure, application coexistence and true total peak need more work.

## Not Yet Complete

- No live microphone, user listening-quality or Thai/English/number accuracy study.
- Short synthesized outputs were inconsistently recognized by independent ASR;
  proper names also remain imperfect. A successful waveform is not proof of accuracy.
- No audio chunk streaming: the complete short response is returned before playback.
- No automatic acoustic barge-in/full-duplex. Clicking the microphone while playing
  stops playback; the end button cancels inference by terminating the isolated group.
- No emotion recognition, speaker identity or robust overlapping-speaker separation.
- Large memory footprint and severe latency under concurrent workload.
- Conversation memory is deliberately short and clears on reset/idle worker exit.

## Reproduce API Trial

From `backend`, with existing owner-approved synthetic WAV files and Metal access:

```sh
.venv/bin/python scripts/test_native_chat_api.py \
  --audio /private/tmp/niva-thai-memory.wav \
  --followup-audio /private/tmp/niva-thai-memory-followup.wav \
  --output data/native-audio/new-api-trial.wav --consent-audio
```

Local asset paths are configured in ignored `backend/local-native-audio.json`.
The local desktop package copies this owner-machine manifest, not 20 GB of
checkpoints or virtual environments. Moving/deleting the workspace assets makes
the experiment unavailable; the UI reports that rather than substituting TTS.
