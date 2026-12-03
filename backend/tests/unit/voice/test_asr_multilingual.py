import asyncio
from pathlib import Path

import httpx
import pytest

from app.config.settings import settings
from app.voice.asr import ASRService, speech_detector


@pytest.fixture(autouse=True)
def isolate_overlap_gate(monkeypatch):
    monkeypatch.setattr(settings, "asr_accuracy_mode", False)
    monkeypatch.setattr("app.voice.asr.prepare_pcm", lambda audio: audio)
    monkeypatch.setattr("app.voice.asr.prepare_recognition_pcm", lambda audio, evidence: audio)
    from app.voice.overlap import overlap_detector
    monkeypatch.setattr(overlap_detector, "analyze", lambda audio: {"verified": True, "detected": False})


@pytest.mark.parametrize("text", ["13:05", "-0.25", "001234", "1,250.50", "50%", "2026-10-19"])
def test_numeric_formats_are_not_mistaken_for_short_english(text):
    assert not ASRService._is_suspicious_short_english(text)


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["Open Chrome", "เปิดไฟล์ README.md port 3109", "ESP32 version 3.8", "001234", "-0.25", "13:05", "Hello", "อยากฟังเพลง Lost Stars", "play Coldplay", "Cool for the Summer", "อยากฟังเพลงลอสตา"])
async def test_verified_multilingual_speech_preserves_exact_primary_text(monkeypatch, text):
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {"verified":True,"speech":True,"longest_speech_ms":800,"peak_probability":.96})
    service = ASRService()
    async def transcript(*args):
        return {"text":text,"raw_text":text,"provider":"typhoon","candidates":[{"provider":"typhoon","text":text}]}
    monkeypatch.setattr(service, "_transcribe", transcript)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["voice_decision"] == "accept"
    assert result["text"] == ("อยากฟังเพลง Lost Stars" if text == "อยากฟังเพลงลอสตา" else text)
    assert result["raw_text"] == text
    assert result["suggested_text"] is None


@pytest.mark.asyncio
async def test_fast_http_reuses_connection_client_and_sends_multilingual_prompt(monkeypatch):
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    requests = []
    async def handler(request):
        requests.append(request)
        return httpx.Response(200, json={"text":"Open ESP32 port 3109"})
    service = ASRService()
    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    service._http_client = client
    try:
        for _ in range(2):
            assert await service._typhoon(b"audio", "audio/wav") == "Open ESP32 port 3109"
        assert service._client() is client
        assert len(requests) == 2
        assert b"English" in requests[0].content
        assert b"Lost Stars" in requests[0].content
    finally:
        await service.close()
    assert client.is_closed


@pytest.mark.asyncio
async def test_fast_primary_does_not_retry_before_local_fallback(monkeypatch):
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    calls = []
    async def unavailable(request):
        calls.append(request)
        return httpx.Response(503, json={"error":"busy"})
    service = ASRService()
    service._http_client = httpx.AsyncClient(transport=httpx.MockTransport(unavailable))
    try:
        with pytest.raises(httpx.HTTPStatusError):
            await service._typhoon(b"audio", "audio/wav")
        assert len(calls) == 1
    finally:
        await service.close()


def test_raw_mode_does_not_run_dictionary_rewriting(monkeypatch):
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    def unexpected(*args):
        pytest.fail("Raw ASR must not read the correction dictionary")
    monkeypatch.setattr(ASRService, "normalize", unexpected)
    assert ASRService()._build_result([{"provider":"typhoon","text":"ESP32 0012"}])["suggested_text"] is None


@pytest.mark.asyncio
async def test_slow_primary_is_cancelled_at_fast_deadline(monkeypatch):
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(settings, "asr_primary_timeout_seconds", 1)
    cancelled = asyncio.Event()
    async def blocked(request):
        try:
            await asyncio.Future()
        finally:
            cancelled.set()
    service = ASRService()
    service._http_client = httpx.AsyncClient(transport=httpx.MockTransport(blocked))
    try:
        with pytest.raises(TimeoutError):
            await service._typhoon(b"audio", "audio/wav")
        assert cancelled.is_set()
    finally:
        await service.close()


@pytest.mark.asyncio
async def test_local_fallback_detects_language_without_translating_or_rewriting(monkeypatch):
    monkeypatch.setattr(settings, "asr_multilingual_enabled", True)
    monkeypatch.setattr(settings, "whisper_language", "th")
    commands = []
    async def create(*args, **kwargs):
        commands.append(args)
        Path(str(args[args.index('-of') + 1]) + '.txt').write_text('เปิด ESP32 port 0012 เวลา 13:05', encoding='utf-8')
        class Process:
            returncode = 0
            async def communicate(self):
                return b'', b''
        return Process()
    monkeypatch.setattr(asyncio, "create_subprocess_exec", create)
    result = await ASRService()._whisper(b"audio")
    assert commands[0][commands[0].index('-l') + 1] == 'auto'
    assert '-tr' not in commands[0]
    assert '--prompt' not in commands[0]
    assert result == 'เปิด ESP32 port 0012 เวลา 13:05'


@pytest.mark.parametrize("text,expected", [
    ("อยากฟังเพลงลอสตา", "อยากฟังเพลง Lost Stars"),
    ("นีว่า เปิดเพลงลอสต์สตาร์ให้หน่อย", "นีว่า เปิดเพลง Lost Stars ให้หน่อย"),
    ("เปิดเพลง Lost Stars", "เปิดเพลง Lost Stars"),
    ("ในว่าเปิดเพลงลอสตาให้หน่อย", "ในว่าเปิดเพลง Lost Stars ให้หน่อย"),
    ("เปิดเพลงloststars", "เปิดเพลง Lost Stars"),
    ("ฉันไม่อยากฟังเพลงลอสตา", "ฉันไม่อยากฟังเพลงลอสตา"),
    ("เพลงลอสตาหมายความว่าอะไร", "เพลงลอสตาหมายความว่าอะไร"),
    ("อยากฟังเพลงลอสตาเวอร์ชันอื่น", "อยากฟังเพลงลอสตาเวอร์ชันอื่น"),
])
def test_confirmed_spelling_is_scoped_not_a_global_transcript_rewrite(text, expected):
    from app.voice.music_spelling import music_command_spelling
    assert music_command_spelling(text) == expected
