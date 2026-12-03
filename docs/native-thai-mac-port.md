# Native Thai Audio on the Owner's Mac

## Latest Result: Native Thai Experiment Connected (2026-10-20)

The full checkpoint is now downloaded, hash checked and ported. A local MPS
audio encoder/speech decoder plus a quantized MLX Llama backbone from the SAME
audio checkpoint now produces Thai audio answers without ASR text as input or
a separate text-conditioned TTS service. The owner selected a separate experimental
conversation mode rather than replacing the existing command voice pipeline.
See [measurements and limitations](native-thai-m5-results.md).

The sections below record earlier investigation stages. Statements about missing
shards, unimplemented inference or no app integration describe those historical
stages, not the latest implementation. Streaming/full-duplex and live microphone
quality remain unverified; this is not the completed final voice target.

## Owner Constraint

Confirmed 2026-10-20: Apple M5, 16 GB unified memory, this Mac only. No external
GPU, cloud voice service, uploading owner recordings or paid training job is
authorized by this request. English-only LFM and the production ASR/LLM/TTS
pipeline do not satisfy the target.

Target: Thai speech input and speech output without an intermediate ASR transcript
as the reasoning input, continuity, playable streaming audio, genuine inference
cancellation and interruption handling. Vocal cues must not become confident
claims about emotions or identity. Tool execution remains permission checked.

## Source Audit Completed

Candidate: `typhoon-ai/llama3.1-typhoon2-audio-8b-instruct`.
Audited revision: `3bf1f90e3d85297fcc8773bac15eb152c60bd72d`.

Initial audit downloaded config, README and source code to
`backend/data/research/typhoon2-audio`. They were read as data, not executed.
The subsequent first port experiment downloaded only shard 1 and the tensor
index. Shard 1 is read with `torch.load(weights_only=True, mmap=True)`, not by
executing the downloaded Python model. Shards 2-4 have not been downloaded.

The Hub metadata lists four PyTorch weight shards:

| File | Bytes |
| --- | ---: |
| pytorch_model-00001-of-00004.bin | 4,884,845,301 |
| pytorch_model-00002-of-00004.bin | 4,915,939,914 |
| pytorch_model-00003-of-00004.bin | 4,915,939,978 |
| pytorch_model-00004-of-00004.bin | 4,647,114,854 |
| Total | 19,363,840,047 |

This exceeds the machine's 17,179,869,184 bytes physical memory before activations,
cache, OS or other applications. File size is not a runtime allocation estimate;
it rules out treating this unmodified release as a small resident voice model.
It does not prove a correctly quantized port could never fit.

Code observations in `modeling_typhoon2audio.py` at the audited revision:

- Lines 88-89 import Fairseq's base model and CodeHiFiGAN implementation.
- Lines 827-842 construct Whisper encoder, BEATs and a speech Q-Former.
- Lines 847-851 load Llama config/tokenizer by remote repository identifier. An
  offline port must resolve these as reviewed local assets, not silently fetch.
- Lines 1270-1287 construct SpeechGeneratorCTC and the vocoder; the comment
  explicitly requires a float32 vocoder while other parts use float16.
- A CUDA default exists at line 1163; it is not proof every operation requires
  CUDA. Likewise, a CPU checkpoint-loading branch at lines 1802-1805 is not proof
  that end-to-end inference supports MPS, quantization or real-time speech.

The installed `mlx-audio==0.6.0` contains no Typhoon/BEATs/Q-Former/CodeHiFiGAN
implementation under those names. No working equivalent graph or weight mapping
has been established. Quantizing a text-only Typhoon model does not supply the
missing audio encoder, speech generator or vocoder.

Primary sources:
- https://huggingface.co/typhoon-ai/llama3.1-typhoon2-audio-8b-instruct/tree/3bf1f90e3d85297fcc8773bac15eb152c60bd72d
- https://huggingface.co/typhoon-ai/llama3.1-typhoon2-audio-8b-instruct/blob/3bf1f90e3d85297fcc8773bac15eb152c60bd72d/modeling_typhoon2audio.py
- https://github.com/scb-10x/typhoon2-audio

## First Numerical Port Experiment Completed

Added `app/voice/typhoon_weights.py` and `scripts/probe_thai_audio_weights.py`.
The tensor index contains 1,358 entries across audio encoders, Q-Former, Llama,
speech generator, projections, normalization and vocoder. The probe supports
only explicitly named Llama linear weights, not full model inference.

Actual source tensor tested on M5:
`llama_model.model.layers.0.self_attn.q_proj.weight`, shape 4096 x 4096.

| Measurement | Result |
| --- | ---: |
| Original tensor, FP16 | 33,554,432 bytes |
| 4-bit packed weights plus float32 scales/biases | 10,485,760 bytes |
| 8-bit packed weights plus float32 scales/biases | 18,874,368 bytes |
| FP32 Metal vs PyTorch relative L2, deterministic eight input vectors | 0.0000010613 |
| 4-bit output relative L2 | 0.1079115 |
| 8-bit output relative L2 | 0.0070635 |

These errors concern one matrix on random vectors, not speech accuracy, WER,
end-to-end model accuracy or proof that either quantization is suitable. The
probe's .20 error ceiling is a coarse corruption guard, not a deployment quality
threshold. Do not assume four-bit is acceptable on every layer.

The initial FP32 comparison failed because M5's default MLX matmul can reduce
precision. The probe now launches with `MLX_ENABLE_TF32=0`, following MLX's
precision documentation, rather than relaxing the FP32 error threshold:
https://ml-explore.github.io/mlx/build/html/usage/precision.html

Observed Metal allocation peak was 77,856,768 bytes for the four-bit probe and
86,245,376 bytes for eight-bit. This excludes PyTorch CPU memory, mmap residency,
OS and other processes. No whole-model RAM-fit claim is made.

The probe exports isolated Safetensors matrices and metadata, never an executable
model or a production-ready checkpoint. Index paths are validated, reads are
restricted to the selected snapshot, unsupported tensor types/sizes fail closed,
and existing outputs are not overwritten. There is no fallback to unsafe pickle
loading or to materializing an entire model.

```sh
cd backend
uv pip install --python .venv-native-audio/bin/python -r requirements-thai-audio-port.txt
.venv-native-audio/bin/python scripts/probe_thai_audio_weights.py \
  --snapshot data/research/typhoon2-audio --bits 8 \
  --output data/native-audio/new-probe-q8.safetensors \
  --report data/native-audio/new-probe-q8.json
```

Artifacts from the actual experiment are `backend/data/native-audio/typhoon-layer0-q4.safetensors`,
`typhoon-layer0-q8.safetensors` and `typhoon-layer0-q8.json`. They are intentionally
not connected to the production runtime. The exported matrix must not be confused
with a full Thai speech model.

## Remaining Port Work

1. Establish tensor inventory and component-specific numerical baselines before
   downloading or converting the full checkpoint. Handle PyTorch `.bin` weights
   with a restricted weights-only loader; never deserialize arbitrary objects.
2. Implement or verify Apple-compatible Whisper/BEATs encoders, Q-Former and the
   learned audio-to-Llama projection with correct shapes and feature alignment.
3. Map Llama and SpeechGeneratorCTC weights into the selected runtime, then test
   a bounded-context quantized backbone. The quantization settings must follow
   measured errors, not a promise that 4-bit preserves Thai accuracy.
4. Port the CodeHiFiGAN graph or verify a compatible local runtime without
   replacing it with a separate text-conditioned TTS system.
5. Stream conversion shard by shard to avoid holding original and converted
   models in RAM together. Measure peak total process memory and system pressure;
   Metal allocator peak alone is insufficient.
6. Verify Thai speech answers, code-switched names, numbers, negation, continuity,
   silence and overlap using consented recordings. Add audio chunk delivery and
   inference cancellation only after single-turn numerical/audio parity passes.

## Current Status

### Additional MPS Runtime Check (2026-10-20)

Tested `optimum-quanto==0.2.7` with the isolated experiment's
`torch==2.14.1`, using a synthetic 512-by-512 linear layer, frozen int4
weights and an MPS forward pass. This did not load or execute Typhoon code,
record the microphone, or send audio to a service. MPS was available, but
the forward pass failed before producing output:

- The installed Ninja executable must be on PATH for extension compilation.
- Quanto's MPS extension requests C++17, while this PyTorch requires C++20.
- A process-local C++20 override passed compilation, but linking failed because
  the generated Torch library search path did not quote `all work`.

No third-party source was patched. No inference-quality or memory-fit result
can be inferred from these failed checks. Quanto remains an unverified runtime
candidate, not an implemented Thai engine. The experiment installed Quanto and
Ninja only into `.venv-native-audio`; production requirements and the desktop
runtime are unchanged. Before a full checkpoint download, resolve and reproduce
this small MPS forward pass, then verify bounded shard loading and all audio
components. Do not enable a Thai native mode on the strength of documentation
that advertises MPS support alone.

### Unpack Compatibility Check Now Passes (2026-10-20)

Added `app/voice/quanto_mps.py`: an explicitly scoped, serial, version-checked
compatibility context for PyTorch 2.14.1 and Quanto 0.2.7. It substitutes tensor
operations for CPU/MPS unpack extensions and restores the original extension
objects on exit. It does not modify installed third-party files or import from
the production backend. It uses a private Quanto interface; the exact version
guard is intentional. Loading/moving a frozen module must occur inside the
context, as CPU dispatch can also unpack weights during device transfer.

Reproduction with `scripts/probe_thai_audio_mps.py` completed on M5 using the
real 4096-by-4096 layer-zero query projection from shard 1:

- All 256 possible packed byte values agree between CPU/MPS for 2 and 4 bits.
- Quantized CPU versus MPS output relative L2: 0.000001141733.
- Quantized versus source FP32 output relative L2: 0.1417474. This is matrix
  quantization error, not a Thai speech accuracy score; quality is unqualified.
- Three MPS forwards: 103.31, 10.52 and 11.07 ms, excluding checkpoint loading,
  quantization, other model layers and all audio processing. These are not
  conversational latency measurements.
- Nine compatibility tests pass in the isolated native-audio environment,
  including extension restoration after failure, nested-context rejection and
  fail-closed version checking. The main backend voice suite passes 176 tests
  and skips this optional PyTorch-dependent test module.

Actual report: `backend/data/native-audio/typhoon-mps-runtime-parity.json`.
The earlier runtime/compiler obstruction now has a tested bypass. The entire
Typhoon graph, Thai speech inference, full model memory fit, streaming and true
cancellation remain unimplemented/unverified. This check does not complete the
owner's requested native Thai conversation feature.

Source feasibility audit and a one-matrix quantized Metal probe completed;
the full Apple port, quantized Thai inference and Thai full-duplex conversation
are **not implemented or verified**. No native Thai
mode has been enabled in the desktop app. The currently usable Thai pipeline is
unchanged and must continue to be described as ASR -> reasoning -> TTS.

Whether a completed port can meet the 16 GB memory and conversational latency
requirements remains unknown. This document is an evidence-backed handoff, not
a claim that the target is achieved or a promise that a future port will fit.
