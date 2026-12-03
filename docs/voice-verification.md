# Voice Verification

NIVA preserves the ASR transcript. Built-in aliases and the owner-confirmed
dictionary produce suggestions, not silent replacements. The review form can
apply a suggestion only through an explicit owner action. Existing memory
controls allow dictionary entries to be removed or updated.

VAD is still required for automatic submission. Silence is discarded; uncertain
speech asks for a repeat. An exact repeat with verified speech follows the
owner's automatic-send setting. Names and numbers are not rewritten using an LLM.

Selective mode calls local Whisper only for suspicious output or primary failure.
Explicit ensemble mode still runs both providers concurrently. Comparison reports
character ranges where providers disagree. These ranges are Unicode code-point
offsets, NOT audio timestamps. Current adapters return text only: real per-word
acoustic confidence, audio-aligned selective re-decoding, and a calibrated
correct/incorrect word classifier are not available. Provider agreement is not
proof of correctness. There is no autonomous self-training or automatic deployment
of new recognition rules.

## Owner-Labelled Recording Evaluation

Create a JSON manifest next to recordings you explicitly consent to process:

```json
[
  {"file": "silence.wav", "expected": ""},
  {"file": "numbers.wav", "expected": "ตั้งเวลา 15 นาที"}
]
```

From `backend`, use the existing Python environment:

```sh
.venv/bin/python scripts/evaluate_voice.py /absolute/path/manifest.json --consent-audio
```

Local-only is the default. `--allow-cloud` additionally permits the configured
Typhoon provider to receive those recordings. The script never records audio,
does not retain new recordings, and prints aggregate error/latency metrics, not
transcripts. Whisper may create transient local decoding files which are cleaned
up after each call. Missing models/providers fail rather than invent results.

The authenticated `POST /runtime/voice/evaluate` also evaluates supplied replay
results (`cases`: `expected`, `actual`, `decision`, `latency_ms`; `approved: true`).
Replay is not evidence that a microphone or provider was exercised.

Include quiet rooms, fan noise, clicks, music, Thai, English, names and numbers.
Compare identical owner-labelled cases before and after changes. Reject regressions
in character error rate, false accepts on silence, or latency. Results do not change
configuration or train models automatically. No real-owner recording benchmark has
been run as part of implementation; owner recordings and consent are required.
# Thai-first transcription update

Owner-requested default: `ASR_REQUIRE_PROVIDER_AGREEMENT=false`. Verified speech
with readable transcription is submitted unchanged, subject to the automatic-send
setting. Secondary disagreement and text-shape scores do not veto it. Silence,
echo suppression and ambiguous weak short-English protection remain enabled.
Unusable transcription requests a repeat; a repeat must match the pending words
or the owner must explicitly confirm/discard. This prioritizes voice usability,
not a guarantee of transcription accuracy. Strict comparison remains available
with `ASR_REQUIRE_PROVIDER_AGREEMENT=true`.

Whisper now defaults to `WHISPER_LANGUAGE=th`; set `WHISPER_LANGUAGE=auto`
explicitly for multilingual automatic detection. This may affect English-only
dictation, so validate with owner-labelled recordings before changing defaults
for a multilingual user. The conversation model selector is not the ASR selector.

A verified, sustained Thai primary transcript may be accepted when the secondary
recognizer outputs another script. Conflicting Thai wording and conflicting
numbers still require review. The original transcript is preserved. Secondary
disagreement remains diagnostic evidence, not calibrated acoustic confidence.
This reduces false rejection; it cannot prove that the primary transcript is correct.

