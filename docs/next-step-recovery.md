# Next-Step Advice And Recovery

## Fast Paths

Deterministic routes marked `should_use_llm=False` no longer invoke the Thai
language-model preprocessor simply because their intent is `question`. Tests
exercise time and app-inventory requests with unavailable model adapters.
Existing explicit app/media/reminder handlers and their permission/readback
requirements are retained; no model call is added to those routes.

## Thinking Ahead

`ควรทำอะไรต่อ`, `ทำอะไรต่อดี`, and `แนะนำขั้นตอนถัดไป` read the current chat's
SecretarySession without executing any step. Running, cancelled and uncertain
steps are described explicitly, never replayed. A missing plan asks for the
goal instead of fabricating work. Context sent to the model contains at most
eight bounded UI-reported steps, not verified evidence or authorization.

Explicit planning requests such as `ช่วยวางแผนแก้โค้ด` route to advice without
tool actions. Guidance distinguishes evidence, missing information, choices
and the proposed next step. A separate explicit request to execute must still
pass normal routing, target, permission and verification checks. Casual social
turns exclude work-state metadata so the assistant does not steer them back
to productivity. No unsolicited monitoring or automatic background work is added.

## Bounded Streaming

The foreground stream has a 45-second inactivity watchdog and a five-minute
overall limit. Server heartbeats every ten seconds indicate connection liveness,
not task progress or successful work. A truncated/cross-run stream fails rather
than dispatching effects. On abandonment the client aborts its own request and
sends a bounded cancellation request for that run; it never retries the POST.
Previously completed effects are not rolled back and may require inspection.
Background jobs retain their separate limits. Very long foreground tasks may
need to be requested as background work.

## Named Project Context

A server-resolved explicit project name now creates an ephemeral 90-second
read association for that chat even without foreground/editor evidence. It
does not rebind global tools, persist a manual selection or approve writes.
It does not pretend an app is open. Missing/ambiguous projects remain unbound,
and the existing permission boundary still controls any later mutation.

## Local Measurement

On 2026-10-22 a direct loopback check reached Ollama with no model loaded.
Two generic Thai test prompts ran through the actual patched OllamaProvider
using the already-installed `qwen2.5:3b` Q4 model; no private dialogue, remote
service, download or microphone audio was used. The same short prompt was
repeated, so the warm sample can benefit from both model residency and prompt
cache reuse. This is not a benchmark against the previous implementation.

| Sample | First content token | Complete response | Characters |
| --- | ---: | ---: | ---: |
| Cold | 2737 ms | 3434 ms | 81 |
| Warm, same prompt | 117 ms | 991 ms | 105 |

These are two observations, not a percentile, latency guarantee or validation
of answer quality. They exclude ASR, the rest of routing/context collection,
tool execution, final answer validation, UI transport and TTS. Live microphone
quality and end-to-end voice latency remain unmeasured.
