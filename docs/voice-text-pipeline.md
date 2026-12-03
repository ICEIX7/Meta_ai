# Active Voice Pipeline (2026-10-21)

NIVA's main chat now uses microphone PCM -> local Qwen3 ASR -> original text
LLM/command dispatch -> local system text-to-speech. Native audio-to-audio is
not called by ChatPanel. Fish remains an inactive scaffold.

Update: the installed desktop pair can use Typhoon primary + Qwen 1.7B review
(see typhoon-qwen-asr.md). Desktop speech now uses /usr/bin/say via a bounded,
cancellable IPC call, selecting Kanya for Thai. Browser-only sessions retain
local Web Speech voices. Verified standalone wake names acknowledge directly,
without the work queue or LLM, even when automatic command submission is off.
Mute and Do Not Disturb are still respected.

- Raw transcription is displayed/submitted, not a rewritten command proposal.
- Existing neural VAD, overlap checks, wake/followup/push modes, draft-before-send,
  echo rejection, command queue, target checks, and risky-action approval remain.
- Local voice selection prefers Thai female system voices at natural pitch and
  rate 0.95. Missing local voices produce an error rather than a remote default.
- Microphone requests can be aborted; late replies are rejected by conversation
  and microphone epochs. Narration is serialized and has a bounded watchdog.
- Desktop ASR has no remote fallback, even if local assets are absent.

Local assets are configured in backend/local-voice.json (Qwen3 ASR 0.6B 8-bit).
This is ASR + text reasoning + TTS, not end-to-end audio generation. Voice cloning
is not active. Naturalness and latency still require a real microphone trial.

Quit older NIVA instances before launching the replacement app so an old native
audio worker does not retain memory or hold the microphone concurrently.
