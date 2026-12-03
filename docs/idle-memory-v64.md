# Idle Memory Management (v64)

- Keeps Qwen3 8B available when local mode is selected; does not download models.
- Default working context is 4096 instead of 8192 tokens. Persisted chat history
  is unchanged, but the model has less room for long inputs in one request.
  OLLAMA_CONTEXT_TOKENS can explicitly restore a larger context.
- Ollama requests retain the model for 60 seconds after use instead of 5 minutes.
- Local speech workers unload after 60 idle seconds; the secondary Thai-only
  crosschecker unloads after at most 15 seconds. New requests cancel expiry;
  expiry acquires the worker lock and never kills an in-flight transcription.
- Both the workspace configuration and packaged desktop use these defaults.
- Returning after an idle unload requires reloading model weights. This reduces
  idle RAM, not necessarily active peak memory or first-response latency.
- No other applications are closed and no existing model is force-stopped.

## Approved Free Cloud Text

The owner subsequently approved free-quota cloud text processing. A metadata
request and synthetic short completion both returned HTTP 200 from the official
Typhoon endpoint. The enabled owner-only cloud profile selects
typhoon-v2.5-30b-a3b-instruct. No real conversation or audio was uploaded for the
smoke test. Typhoon's official documentation describes this hosted API as free
research access with usage limits; it is not the paid Together.ai endpoint.

Free mode pins the provider, endpoint and model, blocks OpenAI/Gemini/other
providers, keeps speech and vision local, and does not silently load a local text
model when the cloud fails. Rate-limit responses produce a bounded cooldown and
an explicit message; the user can switch back to Qwen. Background battery wording
uses the selected cloud provider instead of waking a local text model.

The packaged app reads the approved profile on startup. The standalone workspace
backend remains local-only until started with the approved profile environment.

Before changes, ollama ps reported a loaded qwen2.5:3b model of 2.4 GB with an
8192 context. No ASR worker was running in the observed process snapshot. This
snapshot is not a measurement of the active peak of Qwen3 8B plus ASR.
