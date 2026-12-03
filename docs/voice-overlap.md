# Local overlapping-speech gate

The PCM path now runs Silero speech detection, then a local ONNX speaker
segmentation model, before calling a transcription provider. Overlap or an
unavailable segmentation model returns `voice_decision=repeat` without sending
the audio to ASR. Exact repeated text cannot override that gate.

Model: https://huggingface.co/onnx-community/pyannote-segmentation-3.0
Revision: `733a93b6473d019a773298e08cefa686894b1854`
Artifact: `onnx/model.onnx` (public MIT conversion, not the gated upstream download).
SHA256: `057ee564753071c0b09b5b611648b50ac188d50846bff5f01e9f7bbf1591ea25`
License: [MIT](licenses/pyannote-MIT.txt).

Install for development with `python scripts/install-overlap-model.py`.
The macOS package bundles the weights and license. Startup validates the
bundled digest and replaces outdated/corrupt installed copies; no audio is
uploaded for segmentation. The Python session also validates its model digest.

Input: PCM16 WAV, mono downmix, resampled to 16 kHz, at most 30 seconds.
Inference: CPU, one thread, cached session, serialized execution, 10-second
windows with 5-second overlap. Padding is excluded from decisions.
The seven powerset classes distinguish no speaker, three individual speakers,
and three speaker pairs. Frame step/offset follow the pinned processor config
(270/990 samples). Pair probabilities >=0.65 count as evidence; total overlap
>=200 ms with a continuous run >=150 ms requests a repeat. These are initial
operating thresholds, not calibrated accuracy guarantees.

This is **overlap detection, not waveform source separation**. It does not
extract an owner's voice, identify the owner, guarantee recognition of every
overlap, or stop a lone television speaker being transcribed. Wake-word,
media ducking, close microphone placement and push-to-talk remain useful.
Synthetic-logit tests cover gating policy, not real-room recognition accuracy.
Real microphone evaluation with owner consent is still required before making
accuracy claims or tuning these thresholds.

Local smoke test (2026-10-19): generated macOS Samantha/Daniel speech, 16 kHz
PCM, approximately 6.3 seconds per voice. Both individual voices and a 12.6-second
sequential concatenation returned no overlap; an equal-gain simultaneous mix
returned 5822 ms overlap. Silence returned no overlap. Warm CPU inference was
20 ms for a single window and 36 ms for two; cold load/inference was about
525 ms on this machine. These synthetic examples are not a benchmark for Thai,
distant voices, real microphone noise, or different speaker volume ratios.
