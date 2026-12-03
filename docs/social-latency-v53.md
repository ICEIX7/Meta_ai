# Ordinary Conversation Latency

The free-time question `มีเวลาว่างแล้วทำอะไรดี` was not recognized as casual
conversation. It received the full desktop/workflow guidance even without
relevant screen evidence. A separate Thai semantic pass could also precede
the answer.

## Changes

- Recognize Thai and English free-time conversation.
- For casual turns without an action or screen reference, retain current-chat
  history and preferences but use compact conversational guidance. The base
  persona, safety instructions, tone overrides and professional exceptions remain.
- Skip semantic preprocessing on these turns. Preserve the original transcript;
  this is not an ASR spelling repair or an action authorization.
- Explicit actions, screen references and factual/health questions retain their
  existing routes. A feeling or free-time phrase cannot hide an explicit task.
- Keep the existing 30-second fast-dialogue deadline; no silent retry or canned
  success response was added.

## Local Checks

On the installed qwen2.5:3b, one direct-guidance sample before the change used
13,280 guidance characters, with first text at 7,625 ms and completion at
15,538 ms. A compact-guidance sample used 3,601 characters, with first text at
2,693 ms and completion at 6,970 ms. The compact prompt subsequently gained
short explicit conversational/safety reminders, so that character count is an
intermediate measurement, not a fixed limit.

An authenticated request to the running `/os/run/stream` backend after those
reminders completed successfully: first text 2,483 ms; total 4,008 ms. It used
the screenshot's question, empty current-chat history and automatic mode. These
are individual measurements with different cache states, not latency guarantees
or evidence of a fixed speedup. ASR, audio playback and a physical microphone
were not part of these timings. Long histories and resource contention can
still increase latency.
