"""Opt-in Fish voice-clone output adapter; not connected to live voice routing."""
from dataclasses import dataclass, field
import io
import wave

import httpx


@dataclass(frozen=True)
class FishVoiceConfig:
    api_key: str = field(default="", repr=False)
    reference_id: str = ""
    model: str = "s2-pro"
    cloud_enabled: bool = False
    voice_owner_authorized: bool = False


class FishVoiceError(RuntimeError):
    pass


class FishVoiceOutput:
    ENDPOINT = "https://api.fish.audio/v1/tts"
    MAX_AUDIO_BYTES = 6_000_000

    def __init__(self, config: FishVoiceConfig, *, transport=None):
        self.config = config
        self.transport = transport

    async def render(self, text: str, *, allow_cloud_text: bool = False) -> bytes:
        """Return complete PCM WAV bytes; never upload microphones or clone samples.

        The caller must obtain permission to send this text and must cancel this
        coroutine when playback is cancelled. No retries or paid-model fallback.
        """
        config = self.config
        from app.llm.local_policy import require_model_access
        require_model_access("fish")
        if not config.cloud_enabled or not allow_cloud_text:
            raise FishVoiceError("Cloud speech is disabled or text sharing was not approved")
        if not config.voice_owner_authorized:
            raise FishVoiceError("Voice owner authorization is required")
        if not config.api_key.strip() or not config.reference_id.strip():
            raise FishVoiceError("Fish API key and authorized voice reference ID are required")
        if config.model not in {"s2-pro", "s2.1-pro", "s2.1-pro-free"}:
            raise FishVoiceError("Unsupported Fish model")
        if not isinstance(text, str) or not 1 <= len(text.strip()) <= 1100 or "\x00" in text:
            raise FishVoiceError("Invalid speech text")
        payload = {"text": text, "reference_id": config.reference_id,
                   "format": "wav", "sample_rate": 24000, "latency": "balanced",
                   "normalize": False, "prosody": {"speed": 1.0, "volume": 0}}
        try:
            async with httpx.AsyncClient(transport=self.transport, timeout=httpx.Timeout(20, connect=5),
                                         follow_redirects=False, trust_env=False) as client:
                async with client.stream("POST", self.ENDPOINT, json=payload, headers={
                    "Authorization": f"Bearer {config.api_key}", "model": config.model,
                }) as response:
                    if response.status_code != 200:
                        # Provider bodies may contain private text; never surface them.
                        raise FishVoiceError(f"Fish speech failed (HTTP {response.status_code})")
                    audio = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(audio) + len(chunk) > self.MAX_AUDIO_BYTES:
                            raise FishVoiceError("Fish speech exceeded the audio limit")
                        audio.extend(chunk)
        except httpx.HTTPError:
            raise FishVoiceError("Fish speech connection failed") from None
        try:
            with wave.open(io.BytesIO(audio), "rb") as wav:
                frames = wav.getnframes()
                if (wav.getnchannels() != 1 or wav.getsampwidth() != 2 or wav.getframerate() != 24000
                        or not 0 < frames <= 24000 * 60 or len(wav.readframes(frames)) != frames * 2):
                    raise ValueError("Invalid WAV")
        except (wave.Error, EOFError, ValueError):
            raise FishVoiceError("Fish returned invalid audio") from None
        return bytes(audio)
