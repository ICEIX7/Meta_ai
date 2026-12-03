# Primary Local Model (v58)

The packaged desktop now uses `qwen3:8b` for both fast and smart text profiles.
The fast label controls generation budget, not a fallback to Qwen 2.5 3B.
Launcher environment overrides old per-profile .env entries, which otherwise
kept routing ordinary speech back to 3B. An explicit launcher environment
`NIVA_PRIMARY_LOCAL_MODEL` can select another already installed Ollama model.
There is no automatic download and no new remote provider authorization.

The installed model inspected on 2026-10-24 has 8.2 billion parameters and
Q4_K_M quantization. **8B is not 8-bit**. No Q8 model or local GPT model is
installed by this change. Cloud GPT remains blocked by local-model policy.

Qwen3 text calls disable hidden thinking in both profiles. Context defaults to
8192 tokens, configurable with OLLAMA_CONTEXT_TOKENS (2048..32768). This reduces
the former 16384-token dialogue allocation, so very long conversations may
lose earlier detail sooner. Existing recent-turn bounds and safety checks are
unchanged. Smart generation is bounded at 1024 output tokens; fast structured
commands remain at 320 and fast dialogue at 384/1024 according to request.

Direct local smoke: a short Thai question completed in 14.29 seconds including
6.89 seconds loading the model. A second warm request took 3.54 seconds for
29 output tokens, including 0.19 seconds loading. This is not an end-to-end microphone, context
retrieval, tool-execution, or speech playback latency measurement. A larger
model is not guaranteed to fix timeouts under memory pressure.

Close the old desktop instance before opening v58 to avoid competing voice
workers. The backend protocol changes so the new desktop cannot reuse an old
backend that still routes to 3B. Existing voice, approval, task and workflow
preparation functions remain in place.
