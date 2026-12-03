import asyncio
import io
import wave

import numpy as np
import pytest

from app.config.settings import settings
from app.voice.asr import ASRService
from app.voice.audio import prepare_pcm, prepare_recognition_pcm
from app.voice.overlap import overlap_detector
from app.voice.vad import speech_detector


def wav(samples, rate=48000):
    out = io.BytesIO()
    with wave.open(out, "wb") as f:
        f.setnchannels(1); f.setsampwidth(2); f.setframerate(rate)
        f.writeframes((np.clip(samples, -1, .999) * 32768).astype("<i2").tobytes())
    return out.getvalue()


def decode(audio):
    with wave.open(io.BytesIO(audio), "rb") as f:
        return np.frombuffer(f.readframes(f.getnframes()), dtype="<i2") / 32768, f.getframerate()


def test_resampling_removes_aliasing_without_amplifying_noise():
    t = np.arange(48000) / 48000
    low, rate = decode(prepare_pcm(wav(.01 * np.sin(2 * np.pi * 1000 * t) + .1)))
    high, _ = decode(prepare_pcm(wav(.01 * np.sin(2 * np.pi * 12000 * t))))
    assert rate == 16000 and len(low) == 16000
    assert abs(low.mean()) < .0001
    assert np.sqrt(np.mean(low ** 2)) < .008
    assert np.sqrt(np.mean(high[100:-100] ** 2)) < np.sqrt(np.mean(low ** 2)) / 10
    with pytest.raises((ValueError, wave.Error, EOFError)):
        prepare_pcm(b"bad audio")
    with pytest.raises(ValueError):
        prepare_pcm(wav(np.zeros(48000 * 31)))


def test_recognition_gain_is_bounded_and_trim_preserves_context():
    source = prepare_pcm(wav(.01 * np.sin(np.arange(48000) * .2)))
    samples, _ = decode(prepare_recognition_pcm(source, {"first_speech_ms": 400, "last_speech_ms": 600}))
    assert len(samples) == 16000  # full 0..1000ms capture, including consonant/tail padding
    assert abs(samples).max() <= .041
    loud, _ = decode(prepare_recognition_pcm(prepare_pcm(wav(.99 * np.sin(np.arange(48000) * .2))), {}))
    assert abs(loud).max() <= .901


@pytest.mark.parametrize("left,right,conflict", [
    ("เตือนอีก 15 นาที", "เตือนอีก 50 นาที", True),
    ("ไม่ต้องเปิด Chrome", "เปิด Chrome", True),
    ("Do not delete README", "Delete README", True),
    ("เปิดเพลง Lost Stars", "เปิดเพลง Lost Stars.", False),
    ("เปิดเพลงลอสตา", "เปิดเพลง Lost Stars", False),
    ("นีว่าเปิดยูทูป", "เปิด YouTube", False),
    ("ตัวเลือกหนึ่ง", "你好", False),
])
def test_material_disagreement_is_not_automatic_word_correction(left, right, conflict):
    assert ASRService._material_disagreement([{"provider": "typhoon", "text": left}, {"provider": "whisper", "text": right}]) is conflict


def test_independent_agreement_can_prefer_explicit_english_and_digits():
    from app.voice.code_switch import preferred_code_switch_transcript
    selected = preferred_code_switch_transcript([
        {"provider": "qwen3-asr-1.7b-local", "text": "เปิด อีเอสพีสามสอง"},
        {"provider": "whisper", "text": "เปิด ESP32"},
    ])
    assert selected == {"provider": "whisper", "text": "เปิด ESP32"}
    assert preferred_code_switch_transcript([
        {"provider": "qwen3-asr-1.7b-local", "text": "เปิด ESP32"},
        {"provider": "whisper", "text": "เปิด ESP33"},
    ]) is None


@pytest.mark.asyncio
async def test_accuracy_mode_reviews_critical_fields_without_selecting_longest(monkeypatch):
    monkeypatch.setattr(settings, "asr_accuracy_mode", True)
    monkeypatch.setattr(settings, "typhoon_api_key", "test")
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    service = ASRService()
    monkeypatch.setattr(service, "_whisper_available", lambda: True)
    async def primary(*args):
        return "เปิดเพลง Lost Stars"

    async def secondary(*args):
        return "เปิดเพลง Lost Stars ให้หน่อยนะ"

    monkeypatch.setattr(service, "_typhoon", primary)
    monkeypatch.setattr(service, "_whisper", secondary)
    result = await asyncio.wait_for(service._transcribe(wav(np.sin(np.arange(48000) * .2) * .1), "audio/wav"), 2)
    assert {item["provider"] for item in result["candidates"]} == {"typhoon", "whisper"}
    assert result["text"] == "เปิดเพลง Lost Stars"


@pytest.mark.asyncio
async def test_secondary_timeout_keeps_primary_and_cancels_secondary(monkeypatch):
    monkeypatch.setattr(settings, "asr_accuracy_mode", True)
    monkeypatch.setattr(settings, "typhoon_api_key", "test")
    monkeypatch.setattr(settings, "asr_secondary_timeout_seconds", .02)
    service = ASRService()
    monkeypatch.setattr(service, "_whisper_available", lambda: True)
    cancelled = asyncio.Event()
    async def primary(*args): return "เปิดเพลง Lost Stars"
    async def secondary(*args):
        try: await asyncio.Future()
        finally: cancelled.set()
    monkeypatch.setattr(service, "_typhoon", primary)
    monkeypatch.setattr(service, "_whisper", secondary)
    result = await service._transcribe(wav(np.sin(np.arange(48000) * .2) * .1), "audio/wav")
    assert result["text"] == "เปิดเพลง Lost Stars"
    assert cancelled.is_set()


@pytest.mark.asyncio
async def test_local_recognizer_is_serialized_without_changing_results(monkeypatch):
    service = ASRService()
    active = peak = 0
    async def inference(audio):
        nonlocal active, peak
        active += 1; peak = max(peak, active)
        try:
            await asyncio.sleep(.01)
            return audio.decode()
        finally:
            active -= 1
    monkeypatch.setattr(service, "_run_whisper", inference)
    assert await asyncio.gather(service._whisper(b"first"), service._whisper(b"second")) == ["first", "second"]
    assert peak == 1


@pytest.mark.asyncio
async def test_different_numbers_request_voice_repeat_before_command_submission(monkeypatch):
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(settings, "asr_accuracy_mode", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {"verified": True, "speech": True})
    monkeypatch.setattr(overlap_detector, "analyze", lambda audio: {"verified": True, "detected": False})
    service = ASRService()
    async def result(*args): return {"text": "เตือนอีก 15 นาที", "candidates": [
        {"provider": "typhoon", "text": "เตือนอีก 15 นาที"}, {"provider": "whisper", "text": "เตือนอีก 50 นาที"}]}
    monkeypatch.setattr(service, "_transcribe", result)
    result = await service.transcribe(wav(np.sin(np.arange(48000) * .2) * .1), "audio/wav")
    assert result["text"] == "" and result["raw_text"] == "เตือนอีก 15 นาที"
    assert result["voice_decision"] == "repeat"
    assert result["rejection_reason"] == "asr_material_disagreement"


@pytest.mark.asyncio
async def test_sparse_background_audio_never_reaches_transcription(monkeypatch):
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {"verified": True, "speech": True,
        "duration_ms": 15000, "speech_ms": 1400, "longest_speech_ms": 900})
    service = ASRService()
    async def unexpected(*args): pytest.fail("Sparse background must not reach ASR")
    monkeypatch.setattr(service, "_transcribe", unexpected)
    result = await service.transcribe(wav(np.sin(np.arange(48000)*.2)*.1), "audio/wav")
    assert result["voice_decision"] == "discard"
    assert result["rejection_reason"] == "background_dominated_audio"
