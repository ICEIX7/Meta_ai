import io
import wave

import numpy as np

from app.voice.acoustics import inspect_audio


def wav(samples, rate=16000):
    output = io.BytesIO()
    with wave.open(output, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes((np.clip(samples, -1, .999) * 32768).astype("<i2").tobytes())
    return output.getvalue()


def verified(duration_ms=2000):
    return {"verified": True, "speech": True, "first_speech_ms": 0,
            "last_speech_ms": duration_ms, "speech_ms": duration_ms}


def test_sustained_hum_is_not_treated_as_spoken_command():
    rate = 16000
    time = np.arange(rate * 2) / rate
    report = inspect_audio(wav(.12 * np.sin(2 * np.pi * 220 * time)), verified(), "")
    assert report["vocal_mode"] == "melodic_vocalization"
    assert report["vocal_mode_confidence"] >= .75


def test_readable_sentence_prevents_tonal_audio_from_being_declared_humming():
    rate = 16000
    time = np.arange(rate * 2) / rate
    report = inspect_audio(wav(.12 * np.sin(2 * np.pi * 220 * time)), verified(),
                           "นีว่า ช่วย เปิด เพลง หน่อย")
    assert report["vocal_mode"] == "uncertain"
    assert "readable_transcript_conflict" in report["vocal_mode_evidence"]


def test_unspaced_thai_command_is_not_discarded_as_humming():
    rate = 16000
    time = np.arange(rate * 2) / rate
    report = inspect_audio(wav(.12 * np.sin(2 * np.pi * 220 * time)), verified(),
                           "นีว่าหยุดพูด")
    assert report["vocal_mode"] == "uncertain"
    assert report["vocal_mode_confidence"] < .75
