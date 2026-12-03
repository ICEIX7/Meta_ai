import pytest

from app.voice.assessment import assess_candidates, evaluate_cases
from app.voice.asr import ASRService


@pytest.mark.parametrize("left,right", [
    ("เปิดเพลง Xyra", "เปิดเพลง Zyra"), ("ตั้งเวลา 15 นาที", "ตั้งเวลา 50 นาที"),
    ("ESP32", "ESP82"), ("เล่นเพลง ขึ้นใจ", "เล่นเพลง ชื่นใจ"),
])
def test_disagreement_requires_confirmation_without_rewriting(left, right):
    result = ASRService()._build_result([
        {"provider": "typhoon", "text": left}, {"provider": "whisper", "text": right}])
    assert result["text"] in (left, right)
    assert result["raw_text"] == result["text"]
    assert result["needs_confirmation"]
    assert result["uncertain_spans"]
    assert not result["word_confidence_available"]
    assert not result["audio_timestamps_available"]


def test_identical_output_does_not_manufacture_word_confidence():
    assessment = assess_candidates([{"provider": "typhoon", "text": "Xyra"}], "Xyra")
    assert assessment["uncertain_spans"] == []
    assert not assessment["word_confidence_available"]


def test_dictionary_is_a_suggestion_not_an_automatic_edit(monkeypatch):
    from app.config.settings import settings
    monkeypatch.setattr(settings, "asr_require_provider_agreement", True)
    monkeypatch.setattr(ASRService, "normalize", classmethod(lambda cls, text: "corrected name"))
    result = ASRService()._build_result([{"provider": "typhoon", "text": "strange name"}])
    assert result["text"] == "strange name"
    assert result["suggested_text"] == "corrected name"
    assert result["suggestion_requires_owner_confirmation"]


def test_evaluation_counts_silence_false_accepts_and_text_errors():
    report = evaluate_cases([
        {"expected": "", "actual": "Yeah", "decision": "accept", "latency_ms": 100},
        {"expected": "123", "actual": "123", "decision": "accept", "latency_ms": 200},
    ])
    assert report["false_submissions_on_silence"] == 1
    assert report["exact_match_rate"] == 0.5
    assert report["character_error_rate"] == 4 / 3
    assert not report["settings_changed"]
    assert not report["audio_saved"]


def test_empty_evaluation_not_treated_as_pass():
    with pytest.raises(ValueError):
        evaluate_cases([])


@pytest.mark.parametrize("left,right", [
    ("เปิดเพลง ขึ้นใจ", "เปิดเพลง   ขึ้นใจ!"),
    ("Open Chrome 123", "open chrome 123."),
    ("เตือน ๑๕:๓๐", "เตือน 15:30"),
    ("นีว่า วันนี้อากาศเป็นยังไง", "นีว่า วันนี้อากาศเป็นยังไง?"),
])
def test_presentation_differences_do_not_block_an_unchanged_transcript(left, right):
    result = ASRService()._build_result([
        {"provider": "typhoon", "text": left}, {"provider": "whisper", "text": right}])
    assert result["raw_text"] in (left, right)
    assert not result["uncertain_spans"]
    assert result["agreement"] == 1.0


@pytest.mark.parametrize("left,right", [("1.5", "15"), ("123 45", "12345"), ("X-Y", "XY")])
def test_internal_numeric_and_name_punctuation_remain_significant(left, right):
    result = assess_candidates([{"provider": "whisper", "text": right}], left)
    assert result["uncertain_spans"]


def test_three_provider_agreement_cannot_hide_a_conflicting_candidate():
    result = ASRService()._build_result([
        {"provider": "one", "text": "ตั้งเวลา 15 นาที"},
        {"provider": "two", "text": "ตั้งเวลา 15 นาที"},
        {"provider": "three", "text": "ตั้งเวลา 50 นาที"},
    ])
    assert result["agreement"] < 1.0
    assert result["needs_confirmation"]
