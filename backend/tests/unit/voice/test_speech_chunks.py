import unicodedata

import numpy as np
import pytest

from app.voice.speech_chunks import split_speech_text, join_speech_audio


def test_chunks_preserve_every_character_and_prefer_phrase_boundaries():
    text = "สวัสดีค่ะ วันนี้อากาศดีมาก นีว่าตรวจยืนยันผลแล้วค่ะ"
    chunks = split_speech_text(text, len, limit=23)
    assert "".join(chunks) == text
    assert all(len(chunk) <= 23 for chunk in chunks)
    assert all(not unicodedata.category(chunk[0]).startswith("M") for chunk in chunks)
    assert chunks[0].rstrip() == "สวัสดีค่ะ"


def test_thai_marks_and_leading_vowels_are_not_split():
    text = "นี่คือคำทดสอบเสียงที่มีสระและวรรณยุกต์หลายตำแหน่ง"
    chunks = split_speech_text(text, len, limit=12)
    assert "".join(chunks) == text
    assert all(not unicodedata.category(chunk[0]).startswith("M") for chunk in chunks)
    assert all(chunk[-1] not in "เแโใไ" for chunk in chunks[:-1])


def test_unbreakable_long_identifier_fails_instead_of_truncating():
    with pytest.raises(ValueError):
        split_speech_text("averylongidentifier", len, limit=5)


def test_audio_join_keeps_all_samples_and_softens_only_edges():
    wave = np.ones(1000, dtype=np.float32) * 0.5
    joined = join_speech_audio([wave, wave], 16000)
    assert len(joined) == 2000 + 3200
    assert joined[100] == 0.5 and joined[-100] == 0.5
    assert joined[0] == joined[-1] == 0
    assert np.all(joined[1000:4200] == 0)
    assert np.all(wave == 0.5)


def test_sentence_boundary_gets_longer_pause_than_phrase_boundary():
    wave = np.ones(1000, dtype=np.float32)
    sentence = join_speech_audio([wave, wave], 16000, ["เสร็จแล้วค่ะ", "ต่อไป"])
    phrase = join_speech_audio([wave, wave], 16000, ["รายการแรก", "ต่อไป"])
    assert len(sentence) - len(phrase) == 2560


def test_short_sentences_are_separated_even_under_token_budget():
    text = "ตรวจยืนยันแล้วค่ะ ตอนนี้เวลาสองทุ่มครึ่ง"
    chunks = split_speech_text(text, len, limit=60)
    assert len(chunks) == 2 and "".join(chunks) == text
