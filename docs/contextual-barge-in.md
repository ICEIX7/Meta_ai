# Contextual Barge-In

Local speech is prepared as bounded WAV chunks using the same installed Mac
voices. Chunks are played through an application-owned Web Audio gain node;
one following chunk is prefetched. No system or media volume is changed.
Verified interruption ramps NIVA's current chunk to zero over 160ms, invalidates
old narration/late synthesis and prevents subsequent chunks from starting.
The old direct-speech/browser paths remain fallbacks if the bridge lacks the
renderer API; those fallbacks cannot promise gain fading.

Barge-in defaults on unless explicitly disabled in `niva:barge-in`. It still
requires the microphone, accepted ASR, verified VAD, verified absence of overlap,
non-echo text and the same conversation/microphone/playback generation.
Addressing NIVA or explicitly saying stop can interrupt. During an engaged
conversation, correction cues such as `เดี๋ยว`, `ไม่ใช่`, `ขอแก้`, `หมายถึง`,
`wait` or `actually` do not require repeating the wake name. This is NOT
speaker-identity verification; headphones remain advisable. Unverified noise,
overlap or echo must not stop speech or submit work.

ASR still processes completed utterances. The 160ms ramp starts AFTER the
utterance is accepted, not at the instant the user starts speaking. ASR/model
latency and overlap gating remain limitations; this is not native full-duplex
audio or perfect echo separation.

The previous user request, interrupted reply and fully played chunk prefix
are retained for the matching new turn for at most three minutes in the same
chat. A partly played chunk is not asserted heard. This metadata is not kept
as permanent memory or reused for an unrelated command. Late ASR after natural
reply completion can still become the next turn if its playback generation
has not changed; ordinary chat history then supplies continuity.

A confirmed new interruption clears obsolete pending voice commands and pauses
unfinished secretary plan steps. It does not cancel or undo an already running
tool. A new interpretation is processed after that active effect can settle;
completed effects require readback, and risky new work still requires approval.
Typed new turns use the same interruption context and fading path. An explicit
stop-speaking command does not itself undo work.

Local temporary WAVs are private and deleted after rendering. No microphone
recording, new cloud voice service or cloned voice is introduced. Tests cover
gain scheduling, cancellation, stale preparation, heard-prefix accounting,
chat/TTL boundaries, echo/overlap rejection, queue replanning and prompt scope.
Device audibility, real owner barge-in timing and echo performance need a live
microphone/speaker test and are not certified by synthetic fixtures.
