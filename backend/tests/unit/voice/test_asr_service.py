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


@pytest.mark.parametrize("text", ["- Yeah.", "Yes", "Okay.", "Thank you."])
def test_single_provider_acknowledgements_require_confirmation(text):
    result = ASRService()._build_result([{"provider": "typhoon", "text": text}])
    assert result["text"] == text
    assert result["needs_confirmation"] is True


@pytest.mark.parametrize("text", ["Open Chrome", "12345", "Play music", "นีว่า เปิดเพลง"])
def test_real_commands_are_not_blocked_by_acknowledgement_guard(text):
    result = ASRService()._build_result([{"provider": "typhoon", "text": text}])
    assert result["needs_confirmation"] is False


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

    assert result["text"] == "นีว่า เปิด Google Chrome"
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
async def test_asr_fast_path_skips_whisper_for_clean_typhoon_result(monkeypatch):
    service = ASRService()
    monkeypatch.setattr(settings, "typhoon_api_key", "test-key")
    monkeypatch.setattr(settings, "asr_fast_path_enabled", True)
    monkeypatch.setattr(settings, "whisper_fallback_enabled", True)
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
