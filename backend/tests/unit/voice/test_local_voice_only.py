import pytest
from app.config.settings import settings
from app.voice.asr import asr_service
from app.voice.mlx_asr import mlx_asr


@pytest.mark.asyncio
async def test_local_voice_failure_never_uploads_to_fallback_provider(monkeypatch):
    monkeypatch.setattr(settings, "voice_local_only", True)
    monkeypatch.setattr(asr_service, "_whisper_available", lambda: False)
    monkeypatch.setattr(mlx_asr, "available", lambda _: False)
    monkeypatch.setattr(asr_service, "_is_quiet_pcm", lambda _: False)
    async def forbidden(*args):
        pytest.fail("Local-only voice must not call another provider")
    monkeypatch.setattr(asr_service, "_typhoon", forbidden)
    monkeypatch.setattr(asr_service, "_whisper", forbidden)
    with pytest.raises(RuntimeError, match="remote voice fallback is disabled"):
        await asr_service._transcribe(b"local-test", "audio/wav")
