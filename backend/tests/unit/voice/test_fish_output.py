import io
import wave

import httpx
import pytest

from app.voice.fish_output import FishVoiceConfig, FishVoiceError, FishVoiceOutput


def wav_bytes():
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24000)
        wav.writeframes(b"\x01\x00" * 2400)
    return buffer.getvalue()


def config(**overrides):
    return FishVoiceConfig(**{ "api_key": "secret", "reference_id": "authorized-voice",
        "cloud_enabled": True, "voice_owner_authorized": True, **overrides})


@pytest.mark.asyncio
@pytest.mark.parametrize("changes,allowed", [({"cloud_enabled": False}, True),
    ({"voice_owner_authorized": False}, True), ({"api_key": ""}, True), ({}, False),
    ({"model": "unknown"}, True)])
async def test_blocked_before_network(changes, allowed):
    def unexpected(request):
        pytest.fail("No outbound request should be made")
    output = FishVoiceOutput(config(**changes), transport=httpx.MockTransport(unexpected))
    with pytest.raises(FishVoiceError):
        await output.render("สวัสดีค่ะ", allow_cloud_text=allowed)


@pytest.mark.asyncio
async def test_authorized_reference_and_exact_text():
    import json
    audio = wav_bytes()
    def respond(request):
        body = json.loads(request.content)
        assert body["text"] == "เปิดเพลง Lost Stars 2 ค่ะ"
        assert body["reference_id"] == "authorized-voice"
        assert body["normalize"] is False
        assert "references" not in body
        assert request.headers["authorization"] == "Bearer secret"
        return httpx.Response(200, content=audio)
    output = FishVoiceOutput(config(), transport=httpx.MockTransport(respond))
    assert await output.render("เปิดเพลง Lost Stars 2 ค่ะ", allow_cloud_text=True) == audio
    assert "secret" not in repr(config())


@pytest.mark.asyncio
@pytest.mark.parametrize("status,content", [(402,b"private-text"),(302,b""),(200,b"not wav")])
async def test_errors_are_private_and_no_retry(status, content):
    calls = []
    def respond(request):
        calls.append(request)
        return httpx.Response(status, content=content)
    output = FishVoiceOutput(config(), transport=httpx.MockTransport(respond))
    with pytest.raises(FishVoiceError) as exc:
        await output.render("สวัสดีค่ะ", allow_cloud_text=True)
    assert "private-text" not in str(exc.value)
    assert len(calls) == 1


@pytest.mark.asyncio
async def test_oversize_audio_rejected():
    output = FishVoiceOutput(config(), transport=httpx.MockTransport(
        lambda request: httpx.Response(200, content=b"x" * 100)))
    output.MAX_AUDIO_BYTES = 50
    with pytest.raises(FishVoiceError, match="limit"):
        await output.render("สวัสดีค่ะ", allow_cloud_text=True)


@pytest.mark.asyncio
async def test_cancel_propagates_without_retry():
    import asyncio
    started = asyncio.Event()
    async def respond(request):
        started.set()
        await asyncio.Event().wait()
    output = FishVoiceOutput(config(), transport=httpx.MockTransport(respond))
    task = asyncio.create_task(output.render("สวัสดีค่ะ", allow_cloud_text=True))
    await started.wait()
    task.cancel()
    with pytest.raises(asyncio.CancelledError):
        await task
