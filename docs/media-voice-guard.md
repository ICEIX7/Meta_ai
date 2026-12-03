# Media Voice Guard And Fast Dialogue Deadlines

An open conversational follow-up window is not evidence of speaker identity.
Capture snapshots an active YouTube duck lease or an in-flight media inspection
before restoring playback volume. That snapshot travels with the audio through
ASR. If media may have been playing, unaddressed speech is not submitted to the
conversation, including Thai advertisements. An explicit wake address or held
push-to-talk still works, subject to existing speech, overlap and echo checks.
Ordinary follow-ups without this media risk retain their existing behavior.

This is conservative gating, not source separation or speaker verification.
An in-flight inspection may require a wake address even when there is no media.
Media outside the supported browser inspection, inaccessible playback, or media
that itself says the wake address can still evade this guard. Live microphone
and loudspeaker rejection have not been certified by these unit tests.

Fast local NIVA dialogue uses a 384-token default response budget; explicit
detailed-answer requests retain 1024 tokens. The 16384-token context window and
structured-command budget remain unchanged. Fast dialogue has a total request
deadline no greater than 30 seconds, respecting any lower configured deadline.
HTTP request cancellation stops waiting; it is not a claim that the model engine
or previously dispatched tools have stopped. No automatic retry is added.
Timeout text no longer suggests switching to an already-active mode/model or
increasing the timeout. These bounds do not establish measured inference speed.
