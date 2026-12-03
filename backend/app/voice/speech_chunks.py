"""Bound speech chunks without dropping characters or splitting Thai marks."""
import re
import unicodedata


def split_speech_text(text, token_count, limit=60):
    chunks = []
    # Keep punctuation/polite sentence endings even below the memory limit.
    phrases = re.split(r"(?<=[.!?。！？;])(?=\s)|(?<=ค่ะ)(?=\s)|(?<=ครับ)(?=\s)|(?<=คะ)(?=\s)|(?<=\n)", text)
    if len(phrases) > 1:
        for phrase in phrases:
            if phrase.strip():
                chunks.extend(split_speech_text(phrase, token_count, limit))
            elif chunks:
                chunks[-1] += phrase
        return chunks
    while text:
        end = 0
        for index in range(1, len(text) + 1):
            if token_count(text[:index]) > limit:
                break
            end = index
        if not end:
            raise ValueError("Speech character exceeds token budget")
        if end < len(text):
            boundaries = [match.end() for match in re.finditer(r"\s+|[.!?。！？;]", text[:end])]
            if boundaries:
                end = boundaries[-1]
            else:
                while end > 0 and (unicodedata.category(text[end]).startswith("M") or text[end - 1] in "เแโใไ"
                                  or (text[end - 1].isascii() and text[end - 1].isalnum() and text[end].isascii() and text[end].isalnum())):
                    end -= 1
                if not end:
                    raise ValueError("Speech word exceeds token budget")
        chunks.append(text[:end])
        text = text[end:]
    return chunks


def join_speech_audio(waves, rate, texts=None):
    import numpy as np
    output = []
    for index, wave in enumerate(waves):
        samples = np.asarray(wave, dtype=np.float32).copy()
        if samples.ndim != 1 or not samples.size or not np.isfinite(samples).all():
            raise ValueError("Invalid speech chunk")
        edge = min(int(rate * 0.002), len(samples) // 2)
        if edge:
            ramp = np.linspace(0, 1, edge, dtype=np.float32)
            samples[:edge] *= ramp
            samples[-edge:] *= ramp[::-1]
        if output:
            previous = texts[index - 1].rstrip() if texts else ""
            sentence_end = bool(re.search(r"[.!?。！？;]$|(?:ค่ะ|ครับ|คะ)$", previous))
            output.append(np.zeros(int(rate * (0.36 if sentence_end else 0.20)), dtype=np.float32))
        output.append(samples)
    if not output:
        raise ValueError("Empty speech")
    return np.concatenate(output)


def apply_speech_cadence(samples, rate, speed=0.85):
    """Pitch-preserving time stretch; never truncate samples or guess phonemes."""
    import numpy as np
    import torch
    import torchaudio
    if not 0.75 <= speed <= 1 or not 8000 <= rate <= 48000:
        raise ValueError("Invalid speech cadence")
    wave = np.asarray(samples, dtype=np.float32)
    if wave.ndim != 1 or not wave.size or not np.isfinite(wave).all():
        raise ValueError("Invalid speech waveform")
    with torch.no_grad():
        audio = torch.from_numpy(wave.copy())
        window = torch.hann_window(1024)
        spectrum = torch.stft(audio, n_fft=1024, hop_length=256, window=window,
                              return_complex=True, pad_mode="constant")
        stretched = torchaudio.transforms.TimeStretch(hop_length=256, n_freq=513, fixed_rate=speed)(spectrum)
        audio = torch.istft(stretched, n_fft=1024, hop_length=256, window=window,
                            length=round(len(wave) / speed)).numpy()
    # Let the playback device settle and let the final consonant decay fully.
    return np.pad(audio, (round(rate * 0.10), round(rate * 0.20)))
