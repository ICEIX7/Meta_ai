import pytest
from app.voice.local_asr_pair import LocalASRPair, needs_review, same_words
from app.config.settings import settings


def test_secondary_thai_model_has_shorter_idle_retention():
    from types import SimpleNamespace
    from app.voice.local_asr_pair import LocalRuntime
    config = SimpleNamespace(mlx_asr_idle_seconds=60)
    assert LocalRuntime('primary').idle_seconds(config) == 15
    assert LocalRuntime('review').idle_seconds(config) == 60


@pytest.mark.parametrize("text", ["เปิดเพลง", "ลดเสียงสามสิบ", "Lost Stars", "เตือน 15:30", "ห้า", "ศูนย์", "ราคาเก้าบาท", ""])
def test_actions_names_numbers_and_empty_text_need_review(text):
    assert needs_review(text)


def test_presentation_only_agreement_never_changes_meaning():
    assert same_words("เปิด เพลง", "เปิดเพลง!")
    assert not same_words("เปิดเพลง", "ปิดเพลง")
    assert not same_words("15", "50")
    assert not same_words("", "")
    assert same_words("เตือน ๑๕:๓๐", "เตือน 15:30")
    assert not same_words("0812", "812")
    assert not same_words("1.5", "15")
    assert not same_words("1 5", "15")
    assert not same_words("๑ ๕", "15")


class Runtime:
    def __init__(self, text, calls, label):
        self.text, self.calls, self.label = text, calls, label
    async def transcribe(self, audio, settings):
        self.calls.append((self.label, audio))
        if isinstance(self.text, Exception):
            raise self.text
        return self.text


@pytest.mark.asyncio
@pytest.mark.parametrize("review,repeat", [("เปิดเพลง", False), ("ปิดเพลง", True), (RuntimeError("offline"), True)])
async def test_review_uses_same_audio_sequentially_and_never_votes(review, repeat):
    pair, calls = LocalASRPair(), []
    pair.review = Runtime("เปิดเพลง", calls, "qwen")
    pair.primary = Runtime(review, calls, "typhoon")
    result = await pair.transcribe(b"original PCM", settings)
    assert calls == [("qwen", b"original PCM"), ("typhoon", b"original PCM")]
    assert result["text"] == "เปิดเพลง"
    assert result["local_review_required"] is repeat


@pytest.mark.asyncio
async def test_clear_thai_chat_does_not_load_reviewer():
    pair, calls = LocalASRPair(), []
    pair.review = Runtime("วันนี้เหนื่อยจัง", calls, "qwen")
    pair.primary = Runtime(RuntimeError("must not run"), calls, "typhoon")
    result = await pair.transcribe(b"audio", settings)
    assert len(calls) == 1
    assert result["crosscheck_completed"] is False


@pytest.mark.asyncio
async def test_only_critical_fields_are_compared_not_polite_fillers():
    pair, calls = LocalASRPair(), []
    pair.review = Runtime('เปิดเพลง ขึ้นใจ ให้หน่อย', calls, 'qwen')
    pair.primary = Runtime('เปิดเพลง ขึ้นใจ ครับ', calls, 'typhoon')
    result = await pair.transcribe(b'audio', settings)
    assert result['crosscheck_completed']
    assert not result['local_review_required']
    assert result['text'] == 'เปิดเพลง ขึ้นใจ ให้หน่อย'


@pytest.mark.parametrize('text', ['อย่าทำ', 'ไม่ต้องนะ', 'ห้ามทำ', 'ชื่อคิทแคท'])
def test_negation_and_named_subjects_are_reviewable(text):
    assert needs_review(text)


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["Open YouTube and play Lost Stars", "เปิดเพลง Lost Stars", "set a timer for 15 minutes", "0812345678", "15.75", "เตือนประชุม Project 123 ตอน 15:30"])
async def test_multilingual_spelling_and_numbers_are_owned_by_multilingual_model(text):
    pair, calls = LocalASRPair(), []
    pair.review = Runtime(text, calls, "qwen")
    pair.primary = Runtime(RuntimeError("Thai-only model must not veto English"), calls, "typhoon")
    result = await pair.transcribe(b"same PCM", settings)
    assert calls == [("qwen", b"same PCM")]
    assert result["text"] == text
    assert result["local_review_required"] is False
    assert result["crosscheck_completed"] is False
    assert result["review_scope"] == "multilingual_single_model"


@pytest.mark.asyncio
@pytest.mark.parametrize("left,right", [("ตั้งเตือน 15:30", "ตั้งเตือน 15:50"), ("ลดเสียงห้า", "ลดเสียงเก้า"), ("เปิดเพลง", "ปิดเพลง")])
async def test_thai_action_or_number_disagreement_still_requires_repetition(left, right):
    pair, calls = LocalASRPair(), []
    pair.review = Runtime(left, calls, "qwen")
    pair.primary = Runtime(right, calls, "typhoon")
    assert (await pair.transcribe(b"same PCM", settings))["local_review_required"] is True


@pytest.mark.asyncio
async def test_owner_raw_policy_cannot_bypass_pair_disagreement(monkeypatch):
    from app.voice.asr import ASRService
    from app.voice.vad import speech_detector
    from app.voice.overlap import overlap_detector
    import app.voice.asr as module
    monkeypatch.setattr(settings, "voice_vad_enabled", True)
    monkeypatch.setattr(settings, "asr_require_provider_agreement", False)
    monkeypatch.setattr(module, "prepare_pcm", lambda value:value)
    monkeypatch.setattr(module, "prepare_recognition_pcm", lambda value,evidence:value)
    monkeypatch.setattr(speech_detector, "analyze", lambda _: {"verified":True,"speech":True,"duration_ms":1000,"speech_ms":900})
    monkeypatch.setattr(overlap_detector, "analyze", lambda _: {"verified":True,"detected":False})
    service = ASRService()
    async def transcribe(*args):
        return {"text":"เปิดเพลง","raw_text":"เปิดเพลง","local_review_required":True}
    monkeypatch.setattr(service, "_transcribe", transcribe)
    result = await service.transcribe(b"audio", "audio/wav")
    assert result["voice_decision"] == "repeat"
    assert result["text"] == ""


@pytest.mark.asyncio
@pytest.mark.parametrize("text", ["เปิดเพลง Lost Stars", "Open Chrome on port 3109", "0812345678", "15.75", "๑๕:๓๐"])
async def test_service_keeps_multilingual_transcript_and_evidence(monkeypatch, text):
    from app.voice.asr import ASRService
    from app.voice.local_asr_pair import local_asr_pair
    service = ASRService()
    monkeypatch.setattr(service, "_is_quiet_pcm", lambda _: False)
    monkeypatch.setattr(local_asr_pair, "available", lambda _: True)
    async def transcribe(*args):
        return {"text":text,"provider":"qwen3-asr-1.7b-local","candidates":[{"provider":"qwen3-asr-1.7b-local","text":text}],"local_review_required":False}
    monkeypatch.setattr(local_asr_pair,"transcribe",transcribe)
    result = await service._transcribe(b"speech", "audio/wav")
    assert result["text"] == result["raw_text"] == text
    assert result["provider"] == "qwen3-asr-1.7b-local"


@pytest.mark.asyncio
async def test_empty_multilingual_result_is_not_a_command(monkeypatch):
    from app.voice.asr import ASRService
    from app.voice.local_asr_pair import local_asr_pair
    service = ASRService()
    monkeypatch.setattr(service,"_is_quiet_pcm",lambda _:False)
    monkeypatch.setattr(local_asr_pair,"available",lambda _:True)
    async def transcribe(*args):
        return {"text":"","candidates":[{"provider":"qwen3-asr-1.7b-local","text":""}]}
    monkeypatch.setattr(local_asr_pair,"transcribe",transcribe)
    result = await service._transcribe(b"speech", "audio/wav")
    assert result["no_speech"] is True
    assert result["text"] == ""
