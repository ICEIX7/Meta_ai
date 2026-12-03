# NIVA Voice on Apple Silicon, 16 GB

## Implemented

- Optional Qwen3-ASR 0.6B 8-bit, running locally on Metal through
  `mlx-qwen3-asr==0.4.4`, in `backend/.venv-mlx-asr`. The production backend's
  Python dependencies are not replaced. No CUDA or PyTorch is needed here.
- A serial private-pipe subprocess keeps one small speech model warm across
  utterances. It exits after 60 idle seconds to release Metal memory.
- Existing verified speech/overlap gates still run before transcription. The
  local result preserves English names and numbers, rather than translating or
  rewriting the owner's words. A healthy local result skips cloud and Whisper.
- The subprocess is offline, uses a local model directory, and cannot fetch a
  missing model. Timeout/cancellation kills and reaps it. Temporary input WAVs
  are removed on success, failure and cancellation. No HTTP speech server opens.
- Worker failure retains previously configured ASR fallback behavior, which may
  include a cloud provider if already configured. This is not an application-wide
  guarantee of offline operation. Empty local transcripts are discarded rather
  than sent to another model to invent words.

## Local Installation

```sh
cd backend
uv venv .venv-mlx-asr --python 3.13
uv pip install --python .venv-mlx-asr/bin/python -r requirements-mlx-asr.txt
```

Model used: `moona3k/mlx-qwen3-asr-0.6b-8bit`, downloaded once to
`backend/models/qwen3-asr-0.6b-8bit` (approximately 801 MB per model publisher).
The dependency directory, model weights and `local-voice.json` are gitignored.
The model contains Safetensors and tokenizer/configuration assets, not custom
model Python code. This path does not enable `trust_remote_code`.

The owner-local `backend/local-voice.json` specifies `enabled`, the absolute
isolated Python path and absolute model path. Packaging copies that manifest,
not the virtual environment or model weights. The desktop passes these paths to
the backend only if installed. This build is tied to this machine's installation;
moving/deleting the workspace disables this local engine. It is not a portable
model installer. Existing environment overrides take precedence.

For backend-only development, enable `MLX_ASR_ENABLED=true` explicitly. Optional
`MLX_ASR_PYTHON` and `MLX_ASR_MODEL_PATH` override auto-detected paths; timeout
defaults to 20 seconds. Library/test default is disabled. The desktop's protocol
revision changes so it does not silently reuse a pre-MLX backend.

## Validation on This Machine

MLX reports Apple M5, 17,179,869,184 bytes unified memory. No microphone was
recorded. Tests used macOS synthesized speech written to WAV:

| Input | End-to-end speech path | Observed output |
| --- | --- | --- |
| Thai reminder, cold worker | 8.106 s | Thai sentence and numeric `8`; wake name became `นี่ว่า` |
| English Lost Stars + volume | 1.752 s warm | `Neva play Lost Stars and set volume to thirty percent.` |
| Thai reminder, repeated | 1.975 s warm | Same Thai output as first pass |

These durations include VAD/overlap and local inference, not downstream tools or
speech playback. A preceding direct adapter cold run took 14.525 s, showing cold
start variability. Values are observations, not latency guarantees. Thai wake
name spelling remains imperfect. There is no accuracy percentage or improvement
claim against the old engine without owner-labelled recordings in the real room.

Unit tests cover local-primary routing, preservation of names/numbers, empty
results, existing fallback, unsupported platforms and worker timeout cleanup.
Existing voice tests remain enabled and separate from actual GPU tests.

## Not Yet Implemented

This is still ASR -> reasoning/tools -> TTS, not a native end-to-end speech model.
The existing guarded interruption runtime remains unchanged. No new claim of
full duplex, emotional understanding, speaker identification or source separation
is made. The CUDA-only Typhoon2-Audio experiment remains isolated and disabled.

Sources checked 2026-10-20:
- https://github.com/moona3k/mlx-qwen3-asr
- https://huggingface.co/moona3k/mlx-qwen3-asr-0.6b-8bit
- https://huggingface.co/Qwen/Qwen3-ASR-0.6B (Thai and English supported)
