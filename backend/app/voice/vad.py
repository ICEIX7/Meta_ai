"""Local Silero ONNX gate. Missing models fail closed, never as speech."""
import io
import math
from pathlib import Path
import threading
import wave

from app.config.settings import settings


class SpeechDetector:
    def __init__(self):
        self._session = None
        self._path = None
        self._lock = threading.Lock()

    def analyze(self, audio: bytes) -> dict:
        try:
            return self._analyze(audio)
        except Exception:
            return {"verified": False, "speech": False, "reason": "vad_unavailable_or_invalid_audio", "provider": "silero-onnx"}

    def _analyze(self, audio: bytes) -> dict:
        import numpy as np
        import onnxruntime as ort
        from scipy.signal import resample_poly
        ort.disable_telemetry_events()

        with wave.open(io.BytesIO(audio), "rb") as source:
            if source.getsampwidth() != 2 or source.getcomptype() != "NONE":
                raise ValueError("PCM16 WAV required")
            rate, channels = source.getframerate(), source.getnchannels()
            if not 8000 <= rate <= 192000 or source.getnframes() / rate > 30:
                raise ValueError("Unsupported audio duration or sample rate")
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32)
        samples = samples.reshape(-1, channels).mean(axis=1) / 32768.0
        if not len(samples):
            raise ValueError("Empty WAV")
        samples -= samples.mean()
        if rate != 16000:
            divisor = math.gcd(rate, 16000)
            samples = resample_poly(samples, 16000 // divisor, rate // divisor).astype(np.float32)
        path = str(Path(settings.voice_vad_model_path).expanduser().resolve())
        with self._lock:
            if self._session is None or self._path != path:
                options = ort.SessionOptions()
                options.inter_op_num_threads = options.intra_op_num_threads = 1
                session = ort.InferenceSession(path, sess_options=options, providers=["CPUExecutionProvider"])
                self._session, self._path = session, path
            session = self._session
        # Recurrent state belongs to this utterance, never shared between requests.
        state = np.zeros((2, 1, 128), dtype=np.float32)
        context = np.zeros((1, 64), dtype=np.float32)
        active_ms = longest_ms = run_ms = peak = 0.0
        for offset in range(0, len(samples), 512):
            chunk = samples[offset:offset + 512]
            duration_ms = len(chunk) / 16
            chunk = np.pad(chunk, (0, 512 - len(chunk))).reshape(1, 512)
            inputs = np.concatenate((context, chunk), axis=1)
            prediction, state = session.run(None, {"input": inputs, "state": state, "sr": np.array(16000, dtype=np.int64)})
            context = inputs[:, -64:]
            probability = float(prediction.reshape(-1)[0])
            peak = max(peak, probability)
            if probability >= settings.voice_vad_threshold:
                active_ms += duration_ms
                run_ms += duration_ms
                longest_ms = max(longest_ms, run_ms)
            else:
                run_ms = 0.0
        speech = longest_ms >= settings.voice_vad_min_speech_ms
        return {"verified": True, "speech": speech, "provider": "silero-onnx",
                "speech_ms": round(active_ms), "longest_speech_ms": round(longest_ms),
                "duration_ms": round(len(samples) / 16), "peak_probability": round(peak, 4),
                "reason": "speech_detected" if speech else "no_speech_detected"}


speech_detector = SpeechDetector()
