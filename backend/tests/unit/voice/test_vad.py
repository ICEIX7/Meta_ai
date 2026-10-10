import io
import wave

import pytest

from app.config.settings import settings
from app.voice.asr import ASRService
from app.voice.vad import SpeechDetector, speech_detector


@pytest.mark.asyncio
@pytest.mark.parametrize("evidence", [
    {"verified": True, "speech": False, "reason": "no_speech_detected"},
    {"verified": False, "speech": False, "reason": "vad_unavailable_or_invalid_audio"},
])
async def test_rejected_vad_never_calls_provider(monkeypatch, evidence):
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: evidence)
    service = ASRService()

    async def unexpected(*args):
        pytest.fail("Rejected audio reached ASR")

    monkeypatch.setattr(service, "_transcribe", unexpected)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["no_speech"] is True
    assert result["vad"] == evidence
    assert result["text"] == ""


@pytest.mark.asyncio
async def test_speech_evidence_is_attached_to_transcript(monkeypatch):
    evidence = {"verified": True, "speech": True, "speech_ms": 1000}
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: evidence)
    service = ASRService()

    async def provider(*args):
        return {"text": "Open Chrome 123", "confidence": 0.9}

    monkeypatch.setattr(service, "_transcribe", provider)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["vad"] == evidence
    assert result["text"] == "Open Chrome 123"


def test_missing_model_fails_closed(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "voice_vad_model_path", str(tmp_path / "missing.onnx"))
    output = io.BytesIO()
    with wave.open(output, "wb") as source:
        source.setnchannels(1)
        source.setsampwidth(2)
        source.setframerate(16000)
        source.writeframes(bytes(32000))
    result = SpeechDetector().analyze(output.getvalue())
    assert result["verified"] is False
    assert result["speech"] is False


@pytest.mark.asyncio
@pytest.mark.parametrize("text,score,confirmation,no_speech,decision", [
    ("หยุด", 0.9, False, False, "accept"),
    ("ใช่", 0.79, False, False, "repeat"),
    ("ESP32", 0.8, False, False, "accept"),
    ("yes", 0.9, True, False, "repeat"),
    ("", 0.0, False, True, "discard"),
    ("test", float("nan"), False, False, "repeat"),
])
async def test_authoritative_voice_decision(monkeypatch, text, score, confirmation, no_speech, decision):
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {
        "verified": True, "speech": True, "speech_ms": 256,
    })
    service = ASRService()

    async def provider(*args):
        return {"text": text, "confidence": score, "needs_confirmation": confirmation, "no_speech": no_speech}

    monkeypatch.setattr(service, "_transcribe", provider)
    assert (await service.transcribe(b"audio", "audio/wav"))["voice_decision"] == decision
