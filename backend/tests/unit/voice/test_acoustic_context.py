from types import SimpleNamespace
import numpy as np
import pytest

from app.voice.audio import _encode
from app.voice.acoustics import inspect_audio, VoiceObservations, affective_delivery
from app.voice.critical_words import critical_disagreement, dictionary_suggestions
from app.voice.assessment import evaluate_cases, evaluate_echo


def wav(gain=.1, seconds=2):
    return _encode(np.sin(np.arange(int(16000*seconds))*2*np.pi*180/16000)*gain, 16000)


def evidence(**extra):
    return {'verified': True, 'speech': True, 'first_speech_ms': 100,
        'last_speech_ms': 1800, 'speech_ms': 1300, **extra}


def test_quality_uses_original_capture_and_never_diagnoses_emotion():
    report = inspect_audio(wav(.001), evidence(first_speech_ms=0, last_speech_ms=2000))
    assert 'quiet_captured_speech' in report['warnings']
    assert 'possible_missing_onset' in report['warnings']
    assert 'possible_missing_ending' in report['warnings']
    assert report['emotion'] == 'unknown'
    assert not report['emotion_is_verified']
    assert not report['aec_acoustically_verified']


def test_clipping_and_unverified_speech_do_not_create_mood_cues():
    report = inspect_audio(_encode(np.ones(32000), 16000))
    assert report['clipping_ratio'] == 1
    assert report['delivery_cues'] == []
    assert report['boundary_assessment'] == 'unavailable'


def test_pauses_and_pitch_are_observations_not_emotions():
    report = inspect_audio(wav(), evidence(speech_ms=600))
    assert 'frequent_pauses' in report['delivery_cues']
    assert report['pitch_contour'] == 'stable_or_mixed'
    assert report['emotion'] == 'unknown'


def test_delivery_style_is_tentative_and_never_becomes_verified_emotion():
    energetic = affective_delivery(['strong_delivery', 'rapid_delivery', 'variable_vocal_energy'])
    assert energetic['label'] == 'high_energy_or_urgent_delivery'
    assert energetic['confidence'] < .6
    quiet = affective_delivery(['soft_delivery', 'frequent_pauses'])
    assert quiet['label'] == 'soft_hesitant_or_reflective_delivery'
    assert affective_delivery([])['label'] == 'undetermined'


def test_observation_is_one_use_transcript_bound_and_expires(monkeypatch):
    import app.voice.acoustics as module
    clock = [0.]
    monkeypatch.setattr(module.time, 'monotonic', lambda: clock[0])
    store = VoiceObservations()
    token = store.issue('อย่าปิดเพลง', {'warnings': [], 'delivery_cues': ['frequent_pauses']})
    assert store.consume(token, 'ปิดเพลง') is None
    token = store.issue('อย่าปิดเพลง', {'warnings': [], 'delivery_cues': []})
    assert store.consume(token, 'อย่าปิดเพลง')['emotion'] == 'unknown'
    assert store.consume(token, 'อย่าปิดเพลง') is None
    token = store.issue('hello', {'warnings': [], 'delivery_cues': []})
    clock[0] = 61
    assert store.consume(token, 'hello') is None


@pytest.mark.parametrize('left,right,field', [
    ('อย่าปิดเพลง', 'ปิดเพลง', 'negation'),
    ('เตือน 15:30', 'เตือน 15:50', 'numbers'),
    ('ลดเสียงห้า', 'ลดเสียงเก้า', 'numbers'),
    ('เปิดเพลง', 'ปิดเพลง', 'operations'),
    ('เปิดเพลง ขึ้นใจ', 'เปิดเพลง ชื่นใจ', 'named_targets'),
    ('ลบรายงาน ก', 'ลบรายงาน ข', 'named_targets'),
])
def test_critical_differences_are_not_voted_away(left, right, field):
    assert field in critical_disagreement(left, right)


def test_filler_differences_do_not_veto_a_matching_target():
    assert not critical_disagreement('เปิดเพลง ขึ้นใจ ให้หน่อย', 'เปิดเพลง ขึ้นใจ ครับ')


@pytest.mark.parametrize('left,right', [
    ('ลดเสียงสามสิบเปอร์เซ็นต์', 'ลดเสียง 30 เปอร์เซ็นต์'),
    ('ตั้งเวลา หนึ่งห้าสามศูนย์', 'ตั้งเวลา 1530'),
    ('เปิด ESP32', 'เปิด อีเอสพีสามสอง'),
    ('เปิด VS Code', 'เปิด วีเอสโค้ด'),
])
def test_code_switched_english_and_spoken_numbers_compare_as_same_fields(left, right):
    assert not critical_disagreement(left, right)


@pytest.mark.parametrize('left,right', [
    ('ลดเสียงสามสิบ', 'ลดเสียงห้าสิบ'),
    ('เปิด ESP32', 'เปิด ESP33'),
])
def test_different_spoken_numbers_still_disagree(left, right):
    assert 'numbers' in critical_disagreement(left, right)


def test_dictionary_requires_owner_provenance_and_never_rewrites():
    text = 'เปิดเพลง ลอสตา'
    memory = SimpleNamespace(metadata={'memory_type':'asr_correction', 'heard':'ลอสตา',
        'correct':'Lost Stars', 'verified':True, 'source':'owner_confirmed_dictionary'})
    assert dictionary_suggestions(text, [memory]) == [{'heard':'ลอสตา','correct':'Lost Stars'}]
    memory.metadata['verified'] = False
    assert dictionary_suggestions(text, [memory]) == []
    assert text == 'เปิดเพลง ลอสตา'


def test_grouped_benchmark_and_critical_field_metric():
    report = evaluate_cases([
        {'expected':'เตือน 15:30','actual':'เตือน 15:50','condition':'numbers','decision':'repeat','latency_ms':200},
        {'expected':'สวัสดี','actual':'สวัสดี','condition':'quiet','decision':'accept','latency_ms':50}])
    assert report['critical_field_error_cases'] == 1
    assert report['conditions']['quiet']['exact_match_rate'] == 1
    assert report['p95_latency_ms'] == 200
    assert not report['audio_saved']


def test_echo_replay_requires_explicit_controlled_recordings():
    with pytest.raises(ValueError):
        evaluate_echo(wav(), wav(), wav())
    report = evaluate_echo(wav(.2), wav(.02), wav(.3), far_end_only=True)
    assert report['baseline_measurable']
    assert report['estimated_reference_attenuation_db'] == pytest.approx(20, abs=.1)
    assert not report['aec_acoustically_verified']
    assert not report['near_end_speech_preservation_tested']


@pytest.mark.asyncio
async def test_severe_clipping_cannot_authorize_submission(monkeypatch):
    from app.voice.asr import ASRService
    from unittest.mock import AsyncMock
    service = ASRService()
    monkeypatch.setattr(service, '_transcribe_verified', AsyncMock(return_value={
        'text':'ลบไฟล์', 'raw_text':'ลบไฟล์', 'voice_decision':'accept', 'vad':evidence()}))
    result = await service.transcribe(_encode(np.ones(32000), 16000), 'audio/wav')
    assert result['voice_decision'] == 'repeat'
    assert result['raw_text'] == 'ลบไฟล์'
    assert 'voice_context_id' not in result
