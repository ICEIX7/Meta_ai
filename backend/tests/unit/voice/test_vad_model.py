"""Real local model regression; skipped only when the optional asset is absent."""
import io
from pathlib import Path
import wave

import pytest

from app.config.settings import settings
from app.voice.vad import SpeechDetector


@pytest.mark.parametrize("kind", ["silence", "fan_like_noise", "single_click"])
def test_real_model_rejects_non_speech(kind):
    np = pytest.importorskip("numpy")
    pytest.importorskip("onnxruntime")
    if not Path(settings.voice_vad_model_path).is_file():
        pytest.skip("Local Silero ONNX model not installed")
    samples = np.zeros(16000, dtype=np.int16)
    if kind == "fan_like_noise":
        samples = (np.random.default_rng(42).normal(0, 200, 16000)).astype(np.int16)
    elif kind == "single_click":
        samples[8000:8010] = 16000
    output = io.BytesIO()
    with wave.open(output, "wb") as source:
        source.setnchannels(1)
        source.setsampwidth(2)
        source.setframerate(16000)
        source.writeframes(samples.tobytes())
    result = SpeechDetector().analyze(output.getvalue())
    assert result["verified"] is True
    assert result["speech"] is False
