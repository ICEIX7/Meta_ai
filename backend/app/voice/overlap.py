"""Local speaker-overlap gate, not source separation or identity verification."""
import hashlib
import io
import math
from pathlib import Path
import threading
import wave

from app.config.settings import settings


MODEL_SHA256 = "057ee564753071c0b09b5b611648b50ac188d50846bff5f01e9f7bbf1591ea25"
FRAME_STEP = 270 / 16000
FRAME_OFFSET = 990 / 16000


def overlap_intervals(logits, duration: float, start: float = 0.0):
    import numpy as np

    values = np.asarray(logits, dtype=np.float32)
    if values.ndim != 3 or values.shape[0] != 1 or values.shape[1] == 0 or values.shape[2] != 7 or not np.isfinite(values).all():
        raise ValueError("Invalid segmentation output")
    # Powerset labels 4..6 represent two simultaneous speakers, not speaker turns.
    values = values[0] - values[0].max(axis=-1, keepdims=True)
    probabilities = np.exp(values)
    probabilities /= probabilities.sum(axis=-1, keepdims=True)
    intervals = []
    for index, probability in enumerate(probabilities[:, 4:].sum(axis=-1)):
        center = FRAME_OFFSET + index * FRAME_STEP
        if center >= duration:
            break
        if probability >= 0.65:
            intervals.append((start + max(0, center - FRAME_STEP / 2),
                              start + min(duration, center + FRAME_STEP / 2)))
    return intervals


def summarize_overlap(intervals):
    merged = []
    for left, right in sorted(intervals):
        if merged and left <= merged[-1][1] + 1e-6:
            merged[-1][1] = max(merged[-1][1], right)
        else:
            merged.append([left, right])
    total = sum(right - left for left, right in merged)
    longest = max((right - left for left, right in merged), default=0)
    detected = total >= 0.20 and longest >= 0.15
    return {"verified": True, "detected": detected, "overlap_ms": round(total * 1000),
            "longest_overlap_ms": round(longest * 1000),
            "reason": "overlapping_speech" if detected else "no_overlap_detected",
            "provider": "pyannote-segmentation-3.0-onnx", "source_separation": False}


class OverlapDetector:
    def __init__(self):
        self._session = None
        self._path = None
        self._lock = threading.Lock()

    def analyze(self, audio: bytes) -> dict:
        try:
            return self._analyze(audio)
        except Exception:
            return {"verified": False, "detected": None, "reason": "overlap_detector_unavailable",
                    "provider": "pyannote-segmentation-3.0-onnx", "source_separation": False}

    def _analyze(self, audio: bytes) -> dict:
        import numpy as np
        import onnxruntime as ort
        from scipy.signal import resample_poly

        with wave.open(io.BytesIO(audio), "rb") as source:
            rate, channels = source.getframerate(), source.getnchannels()
            if (source.getsampwidth() != 2 or source.getcomptype() != "NONE" or
                    not 8000 <= rate <= 192000 or not 1 <= channels <= 8 or
                    not 0 < source.getnframes() / rate <= 30):
                raise ValueError("Bounded PCM16 WAV required")
            samples = np.frombuffer(source.readframes(source.getnframes()), dtype="<i2").astype(np.float32)
        samples = samples.reshape(-1, channels).mean(axis=1) / 32768
        samples -= samples.mean()
        if rate != 16000:
            divisor = math.gcd(rate, 16000)
            samples = resample_poly(samples, 16000 // divisor, rate // divisor).astype(np.float32)
        path = Path(settings.voice_overlap_model_path).expanduser().resolve()
        with self._lock:
            if self._session is None or self._path != path:
                if hashlib.sha256(path.read_bytes()).hexdigest() != MODEL_SHA256:
                    raise ValueError("Unrecognized overlap model")
                ort.disable_telemetry_events()
                options = ort.SessionOptions()
                options.inter_op_num_threads = options.intra_op_num_threads = 1
                self._session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
                self._path = path
            intervals = []
            # Overlapping windows retain evidence near chunk boundaries; union
            # below prevents the same acoustic interval being counted twice.
            for offset in range(0, len(samples), 80000):
                chunk = samples[offset:offset + 160000]
                duration = len(chunk) / 16000
                padded = np.pad(chunk, (0, 160000 - len(chunk))).reshape(1, 1, -1)
                logits = self._session.run(None, {"input_values": padded})[0]
                intervals.extend(overlap_intervals(logits, duration, offset / 16000))
                if offset + 160000 >= len(samples):
                    break
        return {**summarize_overlap(intervals), "duration_ms": round(len(samples) / 16)}


overlap_detector = OverlapDetector()
