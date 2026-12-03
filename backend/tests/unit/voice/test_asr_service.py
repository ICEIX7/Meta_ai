import pytest
import io
import math
import struct
import wave

from app.config.settings import settings
from app.voice.asr import ASRService


@pytest.fixture(autouse=True)
def isolate_transcription_provider_tests(monkeypatch):
    # These tests exercise provider selection; the neural gate has separate tests.
    monkeypatch.setattr(settings, "voice_vad_enabled", False)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", True)
    monkeypatch.setattr(settings, "asr_accuracy_mode", False)
    monkeypatch.setattr("app.voice.asr.prepare_pcm", lambda audio: audio)
    monkeypatch.setattr("app.voice.asr.prepare_recognition_pcm", lambda audio, evidence: audio)
    from app.voice.overlap import overlap_detector
    monkeypatch.setattr(overlap_detector, "analyze", lambda audio: {"verified": True, "detected": False})


def pcm_audio(amplitude=0, dc=0, duration=0.5):
    output = io.BytesIO()
    with wave.open(output, "wb") as source:
        source.setnchannels(1)
        source.setsampwidth(2)
        source.setframerate(16000)
        source.writeframes(b"".join(struct.pack("<h", int(dc + amplitude * math.sin(i * 0.12)))
                                  for i in range(int(16000 * duration))))
    return output.getvalue()


@pytest.mark.asyncio
@pytest.mark.parametrize("audio", [pcm_audio(), pcm_audio(dc=2000), pcm_audio(amplitude=10), pcm_audio(amplitude=3000, duration=0.04)])
async def test_acoustic_silence_does_not_invoke_asr(monkeypatch, audio):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")

    async def unexpected(*args):
        pytest.fail("Silence must not reach a transcription provider")

    monkeypatch.setattr(service, "_typhoon", unexpected)
    monkeypatch.setattr(service, "_whisper", unexpected)
    result = await service.transcribe(audio, "audio/wav")
    assert result["no_speech"] is True
    assert result["text"] == ""
    assert result["rejection_reason"] == "acoustic_silence"


@pytest.mark.asyncio
@pytest.mark.parametrize("transcript", ["Open Chrome on port 3109", "12345", "นีว่า เปิด YouTube 25 นาที", ""])
async def test_pcm_signal_preserves_supported_transcripts(monkeypatch, transcript):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: False)

    async def transcribe(*args):
        return transcript

    monkeypatch.setattr(service, "_typhoon", transcribe)
    result = await service.transcribe(pcm_audio(amplitude=2000), "audio/wav")
    assert result["text"] == transcript
    assert bool(result.get("no_speech")) == (not transcript)


def test_asr_normalizes_niva_and_common_app_names():
    text = ASRService.normalize("นี่ว่า เปิด กูเกิลโคม แล้วเปิด วีเอสโคด")

    assert text == "นีว่า เปิด Google Chrome แล้วเปิด Visual Studio Code"


@pytest.mark.parametrize("text,readable", [
    ("นีว่า เปิด YouTube", True),
    ("Open Visual Studio Code", True),
    ("chào bạn, mở nhạc lên", False),
    ("你好 เปิดเพลง", False),
])
def test_readable_transcript_rejects_foreign_media_hallucinations(text, readable):
    assert ASRService._readable_raw(text) is readable


@pytest.mark.asyncio
async def test_local_pair_uses_whisper_only_for_critical_fields(monkeypatch):
    from app.voice.local_asr_pair import local_asr_pair
    service = ASRService()
    monkeypatch.setattr(settings, "voice_vad_enabled", False)
    monkeypatch.setattr(settings, "local_asr_pair_enabled", True)
    monkeypatch.setattr(settings, "asr_accuracy_mode", True)
    monkeypatch.setattr(local_asr_pair, "available", lambda _settings: True)

    async def local_result(_audio, _settings):
        return {"text": "เปิดเพลง 15 นาที", "candidates": [{"provider": "local", "text": "เปิดเพลง 15 นาที"}],
                "local_review_required": False}
    async def close():
        return None
    async def whisper(_audio):
        return "เปิดเพลง 50 นาที"
    monkeypatch.setattr(local_asr_pair, "transcribe", local_result)
    monkeypatch.setattr(local_asr_pair, "close", close)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)
    monkeypatch.setattr(service, "_whisper", whisper)

    result = await service._transcribe(pcm_audio(amplitude=2000), "audio/wav")
    assert result["crosscheck_completed"] is True
    assert result["local_review_required"] is True
    assert result["whisper_review_scope"] == "critical_fields_only"


@pytest.mark.asyncio
@pytest.mark.parametrize("text,alternative,strong,expected", [
    ("นี่ว่า", "你是", True, "accept"),
    ("นีว่า", "你是", False, "repeat"),
    ("นี่ว่า เปิดเพลง", "你是", True, "accept"),
    ("นี่ว่า", "อย่า", True, "repeat"),
])
async def test_verified_wake_only_is_not_blocked_by_foreign_alternative(monkeypatch, text, alternative, strong, expected):
    from app.voice.asr import speech_detector
    service = ASRService()
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {
        "verified": True, "speech": True, "longest_speech_ms": 500 if strong else 256,
        "peak_probability": 0.95,
    })

    async def transcribe(*args):
        return service._build_result([{"provider": "typhoon", "text": text},
                                      {"provider": "whisper", "text": alternative}])

    monkeypatch.setattr(service, "_transcribe", transcribe)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["text"] == text
    assert result["voice_decision"] == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("alternative,speech_ms,speech,expected", [
    ("你和", 1200, True, "accept"),
    ("你和", 256, True, "repeat"),
    ("你和", 1200, False, "discard"),
    ("นีว่าไม่มีความตั้งใจ", 1200, True, "repeat"),
    ("这是完全不同的一段话", 1200, True, "accept"),
])
async def test_short_foreign_fallback_does_not_veto_sustained_thai_primary(monkeypatch, alternative, speech_ms, speech, expected):
    from app.voice.asr import speech_detector
    service = ASRService()
    text = "นีว่า มีความตั้งใจความใส่ใจ"
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {
        "verified": True, "speech": speech, "longest_speech_ms": speech_ms, "peak_probability": 0.95,
    })

    async def transcribe(*args):
        return service._build_result([{"provider": "typhoon", "text": text},
                                      {"provider": "whisper", "text": alternative}])

    monkeypatch.setattr(service, "_transcribe", transcribe)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["voice_decision"] == expected
    if speech:
        assert result["text"] == text


@pytest.mark.parametrize("text,alternative,expected", [
    ("ไปตายซะ", "Bye Taza!", True),
    ("เปิดเพลงขึ้นใจให้หน่อย", "Open a song", True),
    ("ตั้งเวลา 15 นาที", "Set timer 50", False),
    ("เปิดเพลงขึ้นใจ", "เปิดเพลงชื่นใจ", False),
    ("Yeah", "Yeah", False),
    ("", "Bye", False),
])
def test_primary_policy_preserves_thai_without_a_cross_language_veto(text, alternative, expected):
    candidates = [{"provider": "typhoon", "text": text}, {"provider": "whisper", "text": alternative}]
    evidence = {"verified": True, "speech": True, "longest_speech_ms": 600, "peak_probability": .95}
    assert ASRService._can_use_thai_primary(text, candidates, evidence) is expected
    assert ASRService._can_use_thai_primary(text, candidates, {**evidence, "speech": False}) is False


@pytest.mark.asyncio
@pytest.mark.parametrize("raw,other,decision", [
    ("ไปตายซะ", "Bye Taza!", "accept"),
    ("เปิดเพลงขึ้นใจ", "เปิดเพลงชื่นใจ", "accept"),
    ("15", "50", "accept"),
    ("Mirrr BLVCKHEART", "Other name", "accept"),
    ("", "", "repeat"),
])
async def test_owner_raw_policy_preserves_primary_without_dictionary_or_agreement(monkeypatch, raw, other, decision):
    from app.voice.asr import speech_detector
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(speech_detector, "analyze", lambda audio: {
        "verified": True, "speech": True, "longest_speech_ms": 800, "peak_probability": .95})
    service = ASRService()

    async def transcribe(*args):
        return {"text": other, "raw_text": other, "suggested_text": "replacement",
                "needs_confirmation": True, "confidence": .2,
                "candidates": [{"provider": "typhoon", "text": raw}, {"provider": "whisper", "text": other}]}

    monkeypatch.setattr(service, "_transcribe", transcribe)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["text"] == raw
    assert result["voice_decision"] == decision
    assert result["suggested_text"] is None
    assert result["transcript_accuracy_verified"] is False


@pytest.mark.asyncio
async def test_raw_fast_path_does_not_wait_for_secondary_recognizer(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_ensemble_enabled", False)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)

    async def primary(*args):
        return "เปิดเพลงแปลกให้หน่อย"

    async def unexpected(*args):
        pytest.fail("Raw primary mode must not wait for a secondary veto")

    monkeypatch.setattr(service, "_typhoon", primary)
    monkeypatch.setattr(service, "_whisper", unexpected)
    result = await service._transcribe(pcm_audio(amplitude=2000), "audio/wav")
    assert result["text"] == "เปิดเพลงแปลกให้หน่อย"


@pytest.mark.parametrize("text", ["- Yeah.", "Yes", "Okay.", "Thank you."])
def test_single_provider_acknowledgements_require_confirmation(text):
    result = ASRService()._build_result([{"provider": "typhoon", "text": text}])
    assert result["text"] == text
    assert result["needs_confirmation"] is True


@pytest.mark.parametrize("text,confirmation", [
    ("Open Chrome", False), ("12345", False), ("Play music", False), ("นีว่า เปิดเพลง", False),
])
def test_short_english_commands_repeat_while_thai_and_numbers_are_not_blocked(text, confirmation):
    result = ASRService()._build_result([{"provider": "typhoon", "text": text}])
    assert result["needs_confirmation"] is confirmation


def test_asr_normalizes_misheard_roblox_site_name():
    assert ASRService.normalize("เปิด ไซต์โลบอก") == "เปิด Roblox"


def test_asr_normalizes_common_english_code_switch_terms():
    assert ASRService.normalize("เปิดเพลงนี้แบบลิมิกส์ในสปอติฟาย") == "เปิดเพลงนี้แบบ remix ใน Spotify"


def test_asr_flags_chinese_contamination_for_whisper_verification():
    assert ASRService._needs_verification("ตั้งแจ้งเตือนค่ะ 例如晚上十点") is True
    assert ASRService._needs_verification("นีว่า ตั้งแจ้งเตือนตอนสองทุ่ม") is False


@pytest.mark.asyncio
async def test_asr_uses_typhoon_when_available(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_ensemble_enabled", False)
    monkeypatch.setattr(service, "_whisper_available", lambda: False)

    async def fake_typhoon(audio, content_type):
        assert audio == b"wave"
        assert content_type == "audio/wav"
        return "นี่ว่า เปิด โคม"

    monkeypatch.setattr(service, "_typhoon", fake_typhoon)
    result = await service.transcribe(b"wave", "audio/wav")

    assert result["text"] == "นี่ว่า เปิด โคม"
    assert result["suggested_text"] == "นีว่า เปิด Google Chrome"
    assert result["provider"] == "typhoon"
    assert result["confidence"] >= 0.68


@pytest.mark.asyncio
async def test_asr_falls_back_to_local_whisper(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "")
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)

    async def fake_whisper(audio):
        return "นีว่า เปิดเพลง"

    monkeypatch.setattr(service, "_whisper", fake_whisper)
    result = await service.transcribe(b"wave", "audio/wav")

    assert result["provider"] == "whisper"
    assert result["text"] == "นีว่า เปิดเพลง"


@pytest.mark.asyncio
async def test_asr_runs_ensemble_and_flags_large_disagreement(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_ensemble_enabled", True)
    monkeypatch.setattr(settings, "asr_fast_path_enabled", False)
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)

    async def fake_typhoon(audio, content_type):
        return "นีว่า เปิด Visual Studio Code"

    async def fake_whisper(audio):
        return "วันนี้อากาศดีมาก"

    monkeypatch.setattr(service, "_typhoon", fake_typhoon)
    monkeypatch.setattr(service, "_whisper", fake_whisper)

    result = await service.transcribe(b"wave", "audio/wav")

    assert len(result["candidates"]) == 2
    assert result["needs_confirmation"] is True
    assert result["provider"] == "typhoon"


@pytest.mark.asyncio
async def test_fast_ensemble_starts_both_providers_before_either_completes(monkeypatch):
    import asyncio
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_ensemble_enabled", True)
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)
    typhoon_started, whisper_started = asyncio.Event(), asyncio.Event()
    async def typhoon(audio, content_type):
        typhoon_started.set()
        await asyncio.wait_for(whisper_started.wait(), timeout=1)
        return "นีว่า เปิดเพลง"
    async def whisper(audio):
        whisper_started.set()
        await asyncio.wait_for(typhoon_started.wait(), timeout=1)
        return "นีว่า เปิดเพลง"
    monkeypatch.setattr(service, "_typhoon", typhoon)
    monkeypatch.setattr(service, "_whisper", whisper)
    result = await service.transcribe(b"wave", "audio/wav")
    assert {item["provider"] for item in result["candidates"]} == {"typhoon", "whisper"}
    assert not result.get("errors")


@pytest.mark.asyncio
async def test_asr_fast_path_skips_whisper_for_clean_typhoon_result(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
    monkeypatch.setattr(settings, "asr_ensemble_enabled", False)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)

    async def fake_typhoon(audio, content_type):
        return "นีว่า เปิด YouTube"

    async def unexpected_whisper(audio):
        raise AssertionError("clean Typhoon output should use the fast path")

    monkeypatch.setattr(service, "_typhoon", fake_typhoon)
    monkeypatch.setattr(service, "_whisper", unexpected_whisper)

    result = await service.transcribe(b"wave", "audio/wav")

    assert result["provider"] == "typhoon"
    assert result["needs_confirmation"] is False


@pytest.mark.asyncio
async def test_selective_mode_verifies_short_ambiguous_output(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "asr_ensemble_enabled", False)
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: True)
    calls = []
    async def primary(*args):
        calls.append("primary")
        return "Yeah"
    async def verifier(*args):
        calls.append("verifier")
        return "Yes"
    monkeypatch.setattr(service, "_typhoon", primary)
    monkeypatch.setattr(service, "_whisper", verifier)
    result = await service.transcribe(b"wave", "audio/wav")
    assert calls == ["primary", "verifier"]
    assert result["needs_confirmation"] is True


def test_asr_quality_confidence_rejects_contaminated_or_tiny_transcripts():
    assert ASRService._quality_confidence("นีว่า เปิด YouTube") >= 0.68
    assert ASRService._quality_confidence("123") >= 0.68
    assert ASRService._quality_confidence("เอ่อ 例如晚上十点") < 0.68
    assert ASRService._quality_confidence("อา") < 0.68


def test_asr_quality_does_not_reward_hallucinated_command_words():
    command_like = ASRService._quality("เปิดเพลง ตั้งเตือน ลดเสียง")
    ordinary_speech = ASRService._quality("วันนี้ไอซ์รู้สึกเหนื่อยนิดหน่อย")

    assert command_like[1] == ordinary_speech[1]


def test_asr_normalizes_common_mixed_thai_terms():
    assert ASRService.normalize("นีว่า เปิดยูทุป ลดสิบเปอร์เซน แล้วอัปกิตฮับ") == "นีว่า เปิดYouTube ลดสิบเปอร์เซ็นต์ แล้วอัปGitHub"


def test_asr_detects_repeated_silence_hallucination_but_accepts_mixed_language_and_numbers():
    repeated = " ".join(["I'm going to go back and play some more."] * 5)

    assert ASRService._looks_like_silence_hallucination(repeated) is True
    assert ASRService._looks_like_silence_hallucination("Open Visual Studio Code and set volume to 25 percent") is False
    assert ASRService._looks_like_silence_hallucination("นีว่า เปิด YouTube ตอน 20:30") is False
    assert ASRService._needs_verification("25") is False


@pytest.mark.asyncio
async def test_asr_returns_no_speech_for_repetitive_provider_hallucination(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_ensemble_enabled", False)
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(service, "_whisper_available", lambda: False)

    async def fake_typhoon(audio, content_type):
        return " ".join(["I'm going to go back and play some more."] * 5)

    monkeypatch.setattr(service, "_typhoon", fake_typhoon)
    result = await service.transcribe(b"silence", "audio/wav")

    assert result["text"] == ""
    assert result["no_speech"] is True
    assert result["rejection_reason"] == "repetitive_hallucination"


@pytest.mark.parametrize("text", [
    "Thank you", "Thanks for watching", "You", "Subtitles by", "The end", "Music",
])
def test_ambiguous_short_phrases_require_evidence_instead_of_unconditional_deletion(text):
    assert ASRService._looks_like_silence_hallucination(text) is False
    assert ASRService._is_ambiguous_acknowledgement(text) is True


@pytest.mark.parametrize("text", ["hello there", "you", "music"])
def test_short_english_requires_repeat_but_is_not_erased(text):
    assert ASRService._is_suspicious_short_english(text) is True
    assert ASRService._looks_like_silence_hallucination(text) is False


def test_thai_and_long_english_are_not_forced_into_short_english_repeat():
    assert ASRService._is_suspicious_short_english("นีว่า เปิด Chrome") is False
    assert ASRService._is_suspicious_short_english("Please open Google Chrome for me") is False
    assert ASRService._is_suspicious_short_english("12345") is False
    assert ASRService._is_suspicious_short_english("ESP32") is False
    assert ASRService._is_suspicious_short_english("Open Chrome") is False
