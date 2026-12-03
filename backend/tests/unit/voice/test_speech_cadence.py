import numpy as np
import pytest

pytest.importorskip("torch")
pytest.importorskip("torchaudio")
from app.voice.speech_chunks import apply_speech_cadence


def test_slows_speech_without_lowering_pitch_and_keeps_end_padding():
    rate = 16000
    wave = (0.3 * np.sin(2 * np.pi * 440 * np.arange(rate) / rate)).astype(np.float32)
    original = wave.copy()
    output = apply_speech_cadence(wave, rate)
    assert len(output) == round(rate / 0.85) + round(rate * 0.3)
    assert np.all(output[:1600] == 0) and np.all(output[-3200:] == 0)
    content = output[1600:-3200]
    spectrum = np.abs(np.fft.rfft(content))
    pitch = np.fft.rfftfreq(len(content), 1 / rate)[spectrum.argmax()]
    assert abs(pitch - 440) < 3
    assert np.array_equal(wave, original)


def test_invalid_audio_is_never_stretched_into_a_reply():
    for wave in [np.zeros((2, 200)), np.array([np.nan]), np.array([])]:
        with pytest.raises(ValueError):
            apply_speech_cadence(wave, 16000)
