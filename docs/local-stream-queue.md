# Local Inference Responsiveness

## Resource Admission

Ollama calls and the primary local ASR paths share a bounded, per-event-loop
inference queue. One admitted model request runs at a time; queued voice work
has priority 0, interactive requests 10 and TaskManager background work 20.
FIFO applies within each priority. Admission is bounded to 16 waiters and a
30-second wait; request deadlines may be lower. Cancellation, timeout and
worker failure release the slot. Voice can now cancel an isolated Ollama HTTP
generation task, waiting for its cleanup before admission. This does not
cancel the parent execution task, undo tool effects, retry generation or fall
back to another model. Slots without an explicit interruption callback remain
non-preemptible. Desktop tools are never registered as interruptible workers.

This schedules active computation, not resident model memory. It does not
unload MLX workers, manage external Ollama clients or coordinate multiple
backend processes. Resident ASR plus Ollama models can still pressure 16 GB.
Ollama requests retain a bounded five-minute keep-alive, not an unlimited pin.

## Real Text Streaming

For NIVA dialogue inside an execution stream, Ollama emits actual generated
content as request-scoped `response_reset` and `response_delta` events. JSON
tool planning and non-streaming clients keep their previous path. Only content
is exposed, not thinking fields or tool arguments. The stream must include a
completion record; partial data, provider errors and disconnects are not a
completed answer. Repair attempts reset the draft. Queue wait and first-token
times appear as progress metrics without recording microphone content.

The UI displays bounded draft text while sending and replaces it with the
checked final response. Drafts are not saved as conversation, spoken aloud,
used for tool dispatch or treated as verified results. Speech still waits for
the final result; sentence-by-sentence speculative speech is not implemented.

## Extractive Context

Short conversations retain the same history. Long ordinary dialogue selects
recent turns plus older relevant excerpts and explicit owner constraints,
bounded to 9000 characters. Selection preserves original text and roles,
does not invent a summary and never reads another chat. Existing explicit
follow-up/source formatting paths retain their larger source context. This
is request-local selection, not unlimited recall or durable auto-learning.

Unit and simulated UI tests cover queue priority, cancellation, stream lifecycle
and context bounds. An initial sandboxed probe could not reach local Ollama;
the later direct local benchmark in `next-step-recovery.md` measured two short
model responses. No comparative speedup or absence of future faults is claimed.

The initial backend unit run exposed a project-discovery failure, subsequently
fixed by the expiring named-project read association described in
`next-step-recovery.md`. A later full run passed 1142 tests with three skips,
followed by an additional heartbeat regression test.
The initial focused inference/voice/stream/history suite passed all 305 tests.
