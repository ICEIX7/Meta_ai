import io
import wave

import numpy as np
import pytest

from app.config.settings import settings
from app.voice.asr import ASRService
from app.voice.overlap import OverlapDetector, overlap_intervals, summarize_overlap, overlap_detector
from app.voice.vad import speech_detector


def logits(labels):
    values = np.full((1, len(labels), 7), -20.0)
    for index, label in enumerate(labels):
        values[0, index, label] = 0
    return values


def test_single_and_sequential_speakers_are_not_overlap():
    for labels in [[0] * 100, [1] * 100, [1] * 40 + [2] * 60]:
        assert not summarize_overlap(overlap_intervals(logits(labels), 2))["detected"]


def test_two_speakers_and_duplicate_windows():
    intervals = overlap_intervals(logits([1] * 10 + [4] * 30 + [2] * 60), 2)
    result = summarize_overlap(intervals)
    assert result["detected"]
    assert result == summarize_overlap(intervals + intervals)
    assert not result["source_separation"]


def test_short_blip_padding_and_uncertain_probabilities():
    assert not summarize_overlap(overlap_intervals(logits([4] * 5), 1))["detected"]
    assert not summarize_overlap(overlap_intervals(logits([1] * 60 + [4] * 40), .5))["detected"]
    assert not summarize_overlap(overlap_intervals(np.zeros((1, 100, 7)), 2))["detected"]
    with pytest.raises(ValueError):
        overlap_intervals(np.full((1, 10, 7), np.nan), 1)


def test_unavailable_or_bad_audio_is_unknown(monkeypatch, tmp_path):
    detector = OverlapDetector()
    assert detector.analyze(b"invalid")["detected"] is None
    audio = io.BytesIO()
    with wave.open(audio, "wb") as output:
        output.setnchannels(1)
        output.setsampwidth(2)
        output.setframerate(16000)
        output.writeframes(bytes(32000))
    monkeypatch.setattr(settings, "voice_overlap_model_path", str(tmp_path / "missing.onnx"))
    assert detector.analyze(audio.getvalue())["verified"] is False
    (tmp_path / "missing.onnx").write_bytes(b"wrong weights")
    assert detector.analyze(audio.getvalue())["detected"] is None


@pytest.mark.asyncio
@pytest.mark.parametrize("overlap", [
    {"verified": True, "detected": True, "reason": "overlapping_speech", "provider": "test"},
    {"verified": False, "detected": None, "reason": "overlap_detector_unavailable", "provider": "test"},
])
async def test_overlap_stops_before_any_transcription_provider(monkeypatch, overlap):
    monkeypatch.setattr("app.voice.asr.prepare_pcm", lambda audio: audio)
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {"verified": True, "speech": True})
    monkeypatch.setattr(overlap_detector, "analyze", lambda audio: overlap)
    service = ASRService()

    async def unexpected(*args):
        pytest.fail("Mixed or unverified audio must not reach ASR")

    monkeypatch.setattr(service, "_transcribe", unexpected)
    result = await service.transcribe(b"test", "audio/wav")
    assert result["voice_decision"] == "repeat"
    assert not result["no_speech"]
    assert result["text"] == ""


@pytest.mark.asyncio
async def test_strong_near_field_speech_can_recover_from_overlap_false_positive(monkeypatch):
    monkeypatch.setattr("app.voice.asr.prepare_pcm", lambda audio: audio)
    monkeypatch.setattr("app.voice.asr.prepare_recognition_pcm", lambda audio, evidence: audio)
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {
        "verified": True, "speech": True, "longest_speech_ms": 800,
        "peak_probability": .98, "speech_ms": 900, "duration_ms": 1200})
    monkeypatch.setattr(overlap_detector, "analyze", lambda audio: {
        "verified": True, "detected": True, "reason": "overlapping_speech", "provider": "test"})
    service = ASRService()

    async def provider(*args):
        return {"text": "นีว่าหยุดพูด", "raw_text": "นีว่าหยุดพูด", "confidence": .9,
                "candidates": [{"provider": "local", "text": "นีว่าหยุดพูด"}]}

    monkeypatch.setattr(service, "_transcribe", provider)
    result = await service.transcribe(b"test", "audio/wav")
    assert result["voice_decision"] == "accept"
    assert result["overlap"]["detected"] is True
    assert result["overlap"]["review_passed"] is True
