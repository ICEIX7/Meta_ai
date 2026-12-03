# Fish Voice Cloning Output Scaffold

Status: adapter only. Not wired into NIVA's live voice routes, settings, or UI.
No hosted request, voice upload, account creation, or charge has been made.
NIVA's local-only policy remains unchanged.

## Flow

Verified assistant/tool-result text -> text-sharing approval -> FishVoiceOutput
-> authorized reference_id -> bounded PCM WAV -> existing playback queue.

Use a voice you own or have permission to clone. Create the authorized voice
on Fish separately; this scaffold does not upload recordings or train a voice.
Keep API keys on the backend, never in browser storage or frontend variables.

```python
import os
from app.voice.fish_output import FishVoiceConfig, FishVoiceOutput

# Enable these flags only after explicit user approval of cloud processing,
# applicable charges, and permission from the voice owner.
voice = FishVoiceOutput(FishVoiceConfig(
    api_key=os.environ["FISH_API_KEY"],
    reference_id=os.environ["FISH_REFERENCE_ID"],
    model="s2-pro",
    cloud_enabled=True,
    voice_owner_authorized=True,
))
# In an async caller, after approving this text for external processing:
audio_wav = await voice.render("สวัสดีค่ะ นีว่าพร้อมแล้วค่ะ", allow_cloud_text=True)
```

This example is not executed automatically. No configuration is read implicitly.
Cancel the coroutine when the user stops speech. The adapter does not retry,
follow redirects, change models, execute tools, or fall back to other voices.
Audio is buffered and validated before playback; incremental playback is not
implemented yet. A timeout is not proof that the provider did not bill a request.

## Before Live Integration

- Approve hosted processing and its cost/privacy implications; local inference
  needs a separate adapter and performance tests on the M5 16 GB.
- Supply a backend-only API key and an authorized voice reference ID.
- Connect the existing normalized, verified narration text to this adapter.
- Preserve microphone echo protection, cancellation, and playback serialization.
- Measure Thai/English/numeric pronunciation and cold/warm latency using real
  recordings; no quality or latency guarantee has been established here.
- Fish only replaces speech output, not the slow native audio-understanding path.

Official API: https://docs.fish.audio/api-reference/endpoint/openapi-v1/text-to-speech
