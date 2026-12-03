# Voice Recovery Regression Fixes

## Voice Admission

An Ollama request creates a separate child task for HTTP generation and
registers its cancellation callback with the local queue. A queued priority-0
ASR request cancels only that child, waits for cleanup/slot release and then
proceeds. Parent run cancellation remains distinct and propagates normally.
The dedicated interruption exception does not trigger LLMService fallback or
Thai-understanding retry. The old request reports interruption explicitly;
previous tool effects are not undone or repeated. This does not kill Ollama
or other applications and is not proof of instantaneous GPU cancellation.

## Completed Streams

A valid matching `completed` record is terminal. The client cancels its reader
and succeeds without waiting for HTTP EOF or processing later records. A
`closed` record without completion fails immediately. Cross-run/truncated data,
user cancellation and watchdog limits still cannot authorize dispatch or retry.

## Greeting Delivery

See `startup-greeting.md` for renewable pending leases, playback-start
acknowledgement, bounded retries, quiet-mode handling and the crash ambiguity.
FadingSpeech emits the start signal after `source.start()`, not after synthesis.
Legacy fallback speech reports successful completion instead of guessing start.

Unit tests cover actual task cancellation/cleanup, no fallback/retry, valid
terminal streams that never close, stale greeting leases, failed synthesis and
playback-start timing. Simulated browser tests cover retry/no duplicate speech.
Live microphone barge-in and a real reboot are not certified by these tests.
