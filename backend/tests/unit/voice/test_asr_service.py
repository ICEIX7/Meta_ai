import pytest

from app.config.settings import settings
from app.voice.asr import ASRService


def test_asr_normalizes_niva_and_common_app_names():
    text = ASRService.normalize("นี่ว่า เปิด กูเกิลโคม แล้วเปิด วีเอสโคด")

    assert text == "นีว่า เปิด Google Chrome แล้วเปิด Visual Studio Code"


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
    assert ASRService._quality_confidence("เอ่อ 例如晚上十点") < 0.68
    assert ASRService._quality_confidence("อา") < 0.68


def test_asr_quality_does_not_reward_hallucinated_command_words():
    command_like = ASRService._quality("เปิดเพลง ตั้งเตือน ลดเสียง")
    ordinary_speech = ASRService._quality("วันนี้ไอซ์รู้สึกเหนื่อยนิดหน่อย")

    assert command_like[1] == ordinary_speech[1]


def test_asr_normalizes_common_mixed_thai_terms():
    assert ASRService.normalize("นีว่า เปิดยูทุป ลดสิบเปอร์เซน แล้วอัปกิตฮับ") == "นีว่า เปิดYouTube ลดสิบเปอร์เซ็นต์ แล้วอัปGitHub"
