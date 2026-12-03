# Unified NIVA Voice (2026-10-20)

## Speech Cadence (v25, 2026-10-21)

All native speech now receives a 0.85-rate pitch-preserving time stretch through
the installed Torchaudio phase vocoder, not a lowered playback sample rate.
Fixed narration splits at punctuation/newlines/polite sentence endings even
below the token limit; chunk pauses are 200 ms for phrases or 360 ms for sentence
endings before the stretch. A 100 ms lead-in and 200 ms tail protect playback
boundaries. Conversational native audio receives the same time stretch/padding,
but its internal sentence timing is still produced by the model, not text-aligned.

CPU tests verify that 440 Hz retains its pitch, duration follows the chosen rate,
boundary padding is present, and source samples/text are not mutated. This is a
cadence correction, not proof of naturalness or recovery of phonemes that the
native model failed to generate. The prior inference latency remains unresolved.

## Speech Continuity Fix (v24)

Fixed-content narration now follows the upstream model's `synthesize_speech`
training path: full assistant chat template -> all text-token hidden states ->
speech units. Previously it reused next-token predictor states from a different
prompt, which was not the trained fixed-text speech path and could omit sounds.
Content tokens remain pinned and checked; result text is never regenerated.

Chunks prefer phrase/whitespace boundaries and preserve Thai combining marks
and leading vowels. All text is retained. Joining adds 2 ms edge ramps and a
60 ms boundary pause, without overlapping or discarding speech samples.
Conversation playback and notification/result narration now share one queue;
queued replies are not invalidated merely by another non-interrupting narration.

One real CPU trial rendered "ตรวจยืนยันแล้วค่ะ ตอนนี้เวลาสองทุ่มครึ่ง" as a 3.02 s
WAV with nonzero waveform (RMS 0.246), exact text preserved. It took 81.82 s cold,
including 60.98 s speech decoding. This does NOT establish intelligibility or
prove the audible issue is resolved; it also does not improve the latency limit.
No automatic switch back to old speech engines was added.

## Current Replacement (v23)

The main microphone now sends PCM directly to the local native audio model.
There is no call to the old ASR API, fast ASR command route, browser recognizer,
OS `say`, or browser speech synthesis on this application's active voice path.
Legacy APIs/modules remain for compatibility/tests, not as automatic fallbacks.

- Neural VAD and overlap detection still reject silence/unverified speech.
- A closed wake window uses the SAME native model to decode wake evidence;
  a deterministic prefix check requires NIVA before opening the window. This is
  not a dedicated trained keyword detector or guaranteed owner identification.
- Normal conversation consumes original waveform input and returns native audio.
- Structured native commands go through the existing queue, target validation,
  permissions, risky-action confirmation and verified-result feedback rules.
- Tool feedback and desktop notifications use fixed-content native speech
  decoding. Tokens are pinned to the supplied text, and server/client reject
  altered content. This operation IS text-conditioned speech generation by the
  new model; it is not a claim that tool results contain audio inherently.
- Draft-before-send uses the native model's transcription capability, with no
  tools or conversation reply until the user sends. Push-to-talk, continuous and
  wake modes keep their existing controls. Stop/chat-switch discard pending
  native proposals, generation and playback. Requests/narrations are serialized.
- Command and clarification audio remains in bounded session history so a short
  follow-up can use the previous request; actual tool results enter via bounded
  current-chat reference, not an invented success statement.
- Unsupported/failed native audio reports an error. It never silently falls
  back to the removed voice execution paths.

### Hardware Evidence and Limits

Repeated MPS+MLX trials on this M5 produced Metal command-buffer failures and
unreliable wake recognition. The current worker therefore runs Torch audio
encoders/vocoder on CPU (4 threads), while MLX runs the backbone on the GPU.
This is still fully local on the same Mac, with no external voice service.

One three-turn synthetic Kanya trial passed wake acknowledgement, ignoring an
unaddressed sentence, then typed open_app/Calculator handoff in the same session.
No tools were executed by that trial. Measured API times: wake/cold 42.21 s,
unaddressed speech 25.40 s, command 27.04 s. This is far too slow for realtime
conversation; passing these fixtures is not a real-microphone quality guarantee.
Earlier MPS-only narration took 18.47 s cold but that device path is not retained
as the default because of the later stability failures.

Desktop/mobile browser fixtures verify wake -> command -> verified tool receipt
-> native result narration -> native conversation, with zero calls to old ASR
or speech functions. Their microphone/effects are mocked; only WAV decoding and
playback scheduling are real. Physical audibility and broad speaker/noise
robustness remain unproven. Full duplex and subsecond latency are NOT claimed.

## Previous Implementation (v22)

The separate experimental conversation page, its header entry and styles have
been removed. The main chat microphone now handles commands and native audio
conversation. There is no second voice-mode selection UI.

## Actual Architecture

This is deliberately a HYBRID system, not a claim that every operation is now
end-to-end native audio:

1. Existing local Qwen3 ASR plus neural VAD/overlap gates verify the utterance and
   preserve the existing wake word, echo, auto-send and push-to-talk behavior.
2. Explicit short commands go directly to the existing command queue/router.
   They skip the large audio model entirely. Existing target selection, approval,
   result verification and spoken tool feedback remain in place. That feedback
   still uses the existing speech synthesizer, not invented native tool success.
3. Other speech goes as the original WAV to the local native audio model, along
   with a bounded reference from the current chat. Its conversational WAV response
   is played directly with Web Audio, not TTS. The ASR text is a displayed/gating
   result; it is not substituted for waveform input to the native model.
4. The audio model may alternatively propose strict typed JSON (action, target,
   query or numeric delta). Legacy `{ "command": "..." }` remains a delegate.
   The server returns a handoff only and skips speech decoding/vocoding. After
   client chat/microphone epoch checks, the normal command queue executes it.
   Malformed JSON and detected unverified action claims ask for a repeat.

The native model does NOT always format action requests correctly: an actual
pause-music trial replied conversationally rather than emitting JSON. This is why
short recognized commands use the reliable existing route, not a promise that
the model's acknowledgement constitutes execution. Recognition mistakes and
complex/ambiguous handoffs remain possible; existing safety gates are retained.

## Isolation and Cancellation

- Stop execution, disabling the microphone, switching chat or unmounting closes
  the native session and discards stale replies before command dispatch.
- Pending native inference exposes the main stop button. Late model proposals
  cannot enqueue work after the session/client generation changes.
- Typed chat reference is limited to 2,000 characters. The server also bounds
  request size. Model Speech/file/header delimiters are escaped in references
  and retained assistant text, preventing text from introducing audio file inputs.
- When the desktop's local voice manifest is enabled, remote voice fallback is
  disabled. A failed local recognizer reports an error instead of uploading audio.
- The native worker remains offline and has no API credentials or tool surface.

## Measurements and Verification

Mac M5 / 16 GB, existing Kanya synthetic WAVs (not user microphone recordings):

- Verified local recognition of open-calculator: 1,071.7 ms including cold startup.
- Verified local recognition of pause-music next: 163.3 ms.
- Both had `voice_decision=accept`; neither test executed a tool.
- These times exclude utterance capture/end pause, tool execution and speech output.
- Native open-calculator JSON handoff: 17.94 seconds API time, 6.35 seconds model
  generation including initial loading overhead; speech decoding was skipped.
- The pause-music native test was not a valid handoff (see limitation above).

Desktop and mobile browser fixtures tested the main microphone -> fast system
volume action -> verified response; direct native WAV playback for conversation;
native JSON handoff -> one additional volume action; and microphone stop/session
cleanup. Real WAV decoding/playback was used, but device input and tool effects
were mocked. This does not prove real-microphone accuracy or physical audibility.

Backend tests additionally cover strict handoff parsing, no speech generation for
proposals, no tool execution inside the native endpoint, bounded references,
local-only failure, and late-client cancellation. The native model is still large
and slow under memory pressure. No subsecond conversation, reliable emotion
recognition, speaker separation or full-duplex claim is made.

## Verified Command Bridge (v22)

- Allowed proposals: open_app, close_app, pause_media, play_media, volume,
  delegate, clarify. Unknown fields, model-supplied approval, arbitrary tool
  names and invalid numbers are rejected. Missing arguments produce a short
  question. Typed media currently supports YouTube only.
- Proposals survive the command queue as request metadata. The backend pins
  typed app/media operations to their routed targets before execution. An
  unsupported or mismatched route asks again rather than silently changing it.
- Existing executor policies still apply. Pending approvals never execute on
  the client. App open/close uses the desktop bridge's mandatory native dialog;
  a handoff is not approval. The model cannot authorize itself.
- App state is polled after open/quit. System volume is read back separately.
  Browser media retains its verified media-state readback and tab ambiguity
  questions. Merely receiving a successful process exit is not sufficient.
- Recognized side effects are spoken as verified only with a successful,
  matching action_postcondition receipt. Otherwise feedback says unverified,
  failed, or awaiting approval. Tool-result speech remains existing local TTS.
- A real local structured open-app trial produced open_app/Calculator, skipped
  speech decoding, and took 17.74 seconds API / 6.43 seconds generation including
  cold-load overhead. It did not execute an app. Native latency is still high.
- Six browser fixtures cover verified/unverified results, pending approval,
  backend/native clarification, and failed tools. All passed; approval and
  clarification produced zero tool calls. Fixtures mock microphone and effects,
  so they do not establish physical audibility or real-microphone accuracy.
