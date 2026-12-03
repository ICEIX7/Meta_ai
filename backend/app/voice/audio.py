"""Bounded local PCM preparation, with gain applied only after speech is verified."""
import io
import math
import wave


def _decode(audio):
    import numpy as np
    with wave.open(io.BytesIO(audio), "rb") as source:
        rate, channels, frames = source.getframerate(), source.getnchannels(), source.getnframes()
        if (source.getsampwidth() != 2 or source.getcomptype() != "NONE" or not 1 <= channels <= 8
                or not 8000 <= rate <= 192000 or not 0 < frames / rate <= 30):
            raise ValueError("Bounded PCM16 WAV required")
        data = source.readframes(frames)
        if len(data) != frames * channels * 2:
            raise ValueError("Truncated WAV")
    return np.frombuffer(data, dtype="<i2").astype(np.float32).reshape(-1, channels).mean(axis=1) / 32768, rate


def _encode(samples, rate):
    import numpy as np
    output = io.BytesIO()
    with wave.open(output, "wb") as destination:
        destination.setnchannels(1)
        destination.setsampwidth(2)
        destination.setframerate(rate)
        destination.writeframes((np.clip(samples, -1, 32767 / 32768) * 32768).astype("<i2").tobytes())
    return output.getvalue()


def prepare_pcm(audio):
    import numpy as np
    from scipy.signal import resample_poly
    samples, rate = _decode(audio)
    samples -= samples.mean()
    if rate != 16000:
        divisor = math.gcd(rate, 16000)
        samples = resample_poly(samples, 16000 // divisor, rate // divisor).astype(np.float32)
    return _encode(samples, 16000)


def prepare_recognition_pcm(audio, evidence):
    import numpy as np
    samples, rate = _decode(audio)
    first, last = evidence.get("first_speech_ms"), evidence.get("last_speech_ms")
    if isinstance(first, (int, float)) and isinstance(last, (int, float)) and 0 <= first < last:
        # Silero timestamps are frame based. Keep wider acoustic context so a
        # soft initial consonant, an English acronym, or a final digit is not
        # clipped at the recognition boundary.
        start = max(0, int((first - 450) * rate / 1000))
        end = min(len(samples), int((last + 600) * rate / 1000))
        if end > start:
            samples = samples[start:end]
    peak = float(np.max(np.abs(samples)))
    rms = float(np.sqrt(np.mean(samples ** 2)))
    gain = min(4.0, 0.9 / peak, max(1.0, 0.045 / rms)) if peak > 0 and rms > 0 else 1.0
    return _encode(samples * gain, rate)
