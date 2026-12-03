# Local Whisper Backup (v65)

Whisper large-v3-turbo Q5 now runs when the configured local ASR pair fails or
times out, or when no primary local ASR is available. The smaller MLX-only path
also retains this fallback on runtime failure. The installed whisper-cli process
exits after each transcription and is never kept warm.

Before starting Whisper, the backup path acquires the shared local inference
queue at speech priority and closes both primary ASR workers. No audio is sent
to Typhoon cloud, OpenAI or another network transcription service. This is
independent of which cloud text model is selected.

Primary silence, a successful primary result and a pair disagreement do not
invoke Whisper. Existing VAD, overlap, hallucination checks and confirmation
rules remain in force. Cancellation is propagated without starting a backup.
If Whisper is disabled, missing or fails, local-only mode fails closed.

The desktop packages a local-whisper.json manifest, installs it into the runtime
without touching credentials or memory, and validates the executable and model
paths before passing them to the backend. Model weights remain at the owner's
existing local paths; there is no download or extra bundled copy.
