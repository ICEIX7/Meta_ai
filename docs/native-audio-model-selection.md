# Native Audio Model Selection, 2026-10-20

## Decision

Owner constraint confirmed: this M5 only; no external GPU/cloud voice service.
See `native-thai-mac-port.md` for the pinned Typhoon source/weight-size audit.

No evaluated model is currently eligible to replace NIVA's Thai voice on the
owner's Apple M5 with 16 GB. Start real speech-in/speech-out experiments with
LFM2.5-Audio 1.5B 4-bit on MLX, English only. Keep the existing Thai MLX ASR,
reasoning and TTS production path intact. Do not silently translate Thai into an
English-only native engine or present it as Thai support.

| Candidate | Source-backed strengths | Blocking limitation |
| --- | --- | --- |
| LFM2.5-Audio 1.5B | End-to-end audio input/output; MLX implementation | Publisher lists English speech only; no full-duplex claim here |
| MiniCPM-o 4.5 | Official Mac guidance lists M3/M4/M5 16 GB for half-duplex | Spoken conversation is English/Chinese; official full-duplex Mac guidance requires M4 Max and at least 24 GB |
| PersonaPlex 7B | Continuous full-duplex speech | Publisher specifies English; official runtime targets CUDA, community Mac port is separate |
| Qwen3-Omni 30B | Audio input/output, multilingual | Published speech lists do not include Thai; not selected for 16 GB |
| Typhoon2-Audio 8B | Thai/English speech input/output | Official CUDA loader, archived project; not verified on MPS/MLX |

Sources checked directly:
- https://huggingface.co/LiquidAI/LFM2.5-Audio-1.5B
- https://github.com/Blaizzy/mlx-audio/blob/main/docs/models/sts/index.md
- https://github.com/OpenBMB/MiniCPM-o/blob/main/docs/minicpm_o4dot5_en.md
- https://huggingface.co/nvidia/personaplex-7b-v1
- https://huggingface.co/Qwen/Qwen3-Omni-30B-A3B-Instruct
- https://github.com/scb-10x/typhoon2-audio

Text-language support is not evidence of spoken-language support. A fitting model
weight file is not evidence that full-duplex inference fits alongside other apps.
Absence from this shortlist does not prove no other suitable model exists.

## Implemented Experiment

`app/voice/lfm_native.py` adapts the installed MLX Audio implementation to the
existing isolated `NativeAudioSession` interface. The model receives local WAV
audio features directly, then generates interleaved text/audio tokens and decodes
them through its bundled neural audio detokenizer. It does not call ASR or a
separate text-driven TTS engine. The codec/encoder are components of the audio
model; this is not a newly trained NIVA foundation model.

- Require explicitly owner-labelled English (`--language en`). Reject Thai
  before loading MLX or the model. This label is not automatic language detection.
- Preserve existing VAD verification. Unverified speech never invokes generation.
- No microphone capture, tool dispatch, cloud calls, new listening port or desktop
  voice routing was added. Model-generated text cannot authorize tool execution.
- Session history is local and bounded by the existing four audio/answer pairs.
  The generic session contract has unit tests; real multi-turn conversational
  quality has not yet been benchmarked for LFM.
- A 6 GiB Metal allocation limit and 256 MiB allocator cache limit constrain this
  isolated process. This is not a total system RAM limit or an OOM-proof guarantee.
- Output is validated PCM WAV. Decode text through the tokenizer with special
  tokens skipped rather than returning `<|text_end|>` in displayed text.
- Interruptions currently discard completed output; GPU generation itself is not
  interrupted. Playable audio is returned only after full decoding. Streaming
  tokens are not the same as playable streaming speech.

## Reproducible Installation

Use an isolated environment, not the main backend:

```sh
cd backend
uv venv .venv-native-audio --python 3.13
uv pip install --python .venv-native-audio/bin/python -r requirements-native-audio.txt
```

Snapshot used:
- Repository: `mlx-community/LFM2.5-Audio-1.5B-4bit`
- Revision: `55d4de65fa10fa935561aaaa995271d8b8ff2ee0`
- Local directory: `backend/models/lfm2.5-audio-1.5b-4bit`
- Download: about 1.80 GB including bundled codecs/tokenizer assets.
- Dependency: `mlx-audio==0.6.0`, `mlx==0.32.4`.

Weights/config/tokenizers were downloaded explicitly, with no repository Python
model code. Downloads are not triggered by application startup. The CLI sets
Hugging Face/Transformers offline flags for inference. These flags are not an OS
network sandbox. Review the LFM Open License and bundled component licenses before
commercial distribution; do not assume the weights are Apache-2.0.

```sh
.venv-native-audio/bin/python scripts/test_native_audio.py --check --engine lfm-mlx
.venv-native-audio/bin/python scripts/test_native_audio.py \
  --engine lfm-mlx --language en \
  --model-directory models/lfm2.5-audio-1.5b-4bit \
  --audio /absolute/path/to/consented-english.wav \
  --output /absolute/path/to/new-answer.wav --consent-audio
```

Inputs must be bounded WAV recordings with processing consent. Existing output
files are not overwritten. No real owner microphone recordings were collected.

## Observed M5 Results

Input: macOS Samantha synthesized speech, "Hello. What is two plus three? Please
answer in one short sentence."

| Observation | First run | Second run |
| --- | --- | --- |
| Generated text | Two plus three equals five. | Two plus three equals five. |
| Generation/decoding time, excluding initial model loading | 11.597 s | 4.463 s |
| First audio token, not first playable audio | 7.977 s | 2.039 s |
| Peak Metal allocation | 1,935,252,248 bytes | 1,947,474,736 bytes |

The first file was a non-empty 24 kHz mono PCM16 WAV, two seconds long. A separate
post-generation local Qwen3-ASR check transcribed it as "Two plus three equals
five." This check was not part of generation. It is not a human listening score.
The second output is saved at `backend/data/native-audio/english-reply.wav`.

These are two synthetic-input observations, not a benchmark distribution, total
process RSS measurement, real-time guarantee or Thai quality result. Initial
imports/model loading add time. Transformers emitted a model-type warning while
loading the audio tokenizer; real generation succeeded, but upstream compatibility
should be rechecked when dependency versions change.

## Gates Before Main-App Integration

1. Find or train an appropriately licensed Thai speech-in/speech-out model with a
   working Apple runtime; benchmark Thai, English code-switching and numbers.
2. Implement chunked playable audio, actual inference cancellation and robust echo
   handling. Measure perceived first-audio latency and interrupted audio tails.
3. Add authenticated chat-scoped transport, reconnect behavior and memory limits
   without exposing an unauthenticated audio service.
4. Delegate work through existing permission/verification boundaries, not by
   trusting a speech model's generated command text as a new user instruction.
5. Test owner-consented recordings, ambient media, overlap, silence and multiple
   turns before offering this as the default NIVA voice.
