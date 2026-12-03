"""Captured-signal diagnostics, not speaker identification or emotion diagnosis."""
import hashlib
import re
import secrets
import time
from collections import OrderedDict

from app.voice.audio import _decode


def affective_delivery(delivery):
    """Tentative delivery style, never a claim about the speaker's emotion."""
    cues = set(delivery)
    if {'strong_delivery', 'rapid_delivery'} <= cues:
        evidence = ['strong_delivery', 'rapid_delivery']
        if 'variable_vocal_energy' in cues:
            evidence.append('variable_vocal_energy')
        return {'label': 'high_energy_or_urgent_delivery', 'confidence': .56, 'evidence': evidence}
    if 'soft_delivery' in cues and ('frequent_pauses' in cues or 'deliberate_or_hesitant_pacing' in cues):
        return {'label': 'soft_hesitant_or_reflective_delivery', 'confidence': .52,
                'evidence': ['soft_delivery', 'pause_pattern']}
    if 'deliberate_or_hesitant_pacing' in cues:
        return {'label': 'deliberate_or_hesitant_delivery', 'confidence': .46,
                'evidence': ['pause_pattern']}
    if 'strong_delivery' in cues:
        return {'label': 'strong_energetic_delivery', 'confidence': .42, 'evidence': ['strong_delivery']}
    if 'soft_delivery' in cues:
        return {'label': 'soft_delivery', 'confidence': .4, 'evidence': ['soft_delivery']}
    return {'label': 'undetermined', 'confidence': 0.0, 'evidence': []}


def inspect_audio(audio, vad=None, transcript=""):
    import numpy as np
    samples, rate = _decode(audio)
    vad = vad or {}
    duration = len(samples) / rate * 1000
    first, last = vad.get('first_speech_ms'), vad.get('last_speech_ms')
    verified = vad.get('verified') is True and vad.get('speech') is True
    speech = samples
    boundaries = verified and isinstance(first, (int, float)) and isinstance(last, (int, float)) and 0 <= first < last <= duration + 2
    if boundaries:
        speech = samples[max(0, int(first * rate / 1000)):min(len(samples), int(last * rate / 1000))]
    rms = float(np.sqrt(np.mean(speech ** 2))) if len(speech) else 0
    clipping = float(np.mean(np.abs(samples) >= .985))
    warnings = []
    if verified and rms < .006:
        warnings.append('quiet_captured_speech')
    if clipping >= .01:
        warnings.append('clipped_captured_signal')
    if boundaries and first < 40:
        warnings.append('possible_missing_onset')
    if boundaries and duration - last < 40:
        warnings.append('possible_missing_ending')
    delivery = []
    pitch_contour = 'unavailable'
    vocal_mode = 'uncertain'
    vocal_mode_confidence = 0.0
    vocal_evidence = []
    # Relative energy and pauses survive device differences better than absolute
    # loudness. They still cannot establish anger, sadness, sarcasm or identity.
    frame = max(1, rate // 50)
    length = len(speech) // frame * frame
    if verified and length >= frame * 10 and clipping < .01:
        energy = np.sqrt(np.mean(speech[:length].reshape(-1, frame) ** 2, axis=1))
        active = energy[energy > max(.002, float(np.max(energy)) * .12)]
        if len(active) >= 5 and np.percentile(active, 90) / max(.0001, np.percentile(active, 10)) >= 3:
            delivery.append('variable_vocal_energy')
        if boundaries and last - first >= 1500 and vad.get('speech_ms', duration) / (last - first) < .6:
            delivery.append('frequent_pauses')
        # Bounded autocorrelation; Thai lexical tones are not emotion labels.
        from scipy.signal import resample_poly, correlate
        from math import gcd
        divisor = gcd(rate, 8000)
        low = resample_poly(speech, 8000 // divisor, rate // divisor)
        pitches = []
        periodicities = []
        pitched_starts = []
        starts = range(0, max(1, len(low) - 320 + 1), 160)
        for start in starts:
            segment = low[start:start + 320]
            if len(segment) < 320 or np.sqrt(np.mean(segment ** 2)) < .005:
                continue
            segment = (segment - segment.mean()) * np.hanning(320)
            ac = correlate(segment, segment, mode='full', method='fft')[319:]
            lag = int(np.argmax(ac[23:101])) + 23
            periodicity = float(ac[lag] / max(float(ac[0]), 1e-10))
            if periodicity > .6:
                pitches.append(8000 / lag)
                periodicities.append(periodicity)
                pitched_starts.append(start)
        if len(pitches) >= 8:
            ratio = float(np.median(pitches[-3:]) / np.median(pitches[:3]))
            pitch_contour = 'rising' if ratio > 1.2 else 'falling' if ratio < .8 else 'stable_or_mixed'
            delivery.append('pitch_contour_' + pitch_contour)
        # This is deliberately conservative. Thai speech is tonal, so pitch by
        # itself must never be treated as singing. A melodic label requires a
        # long, highly periodic, mostly continuous capture with little speech-
        # like pausing. It is used to prevent a hum from becoming a command.
        frame_count = max(1, (max(0, len(low) - 320) // 160) + 1)
        voiced_ratio = len(pitches) / frame_count
        longest_run = 0
        run = 0
        previous = None
        for start in pitched_starts:
            run = run + 1 if previous is not None and start - previous <= 160 else 1
            longest_run = max(longest_run, run)
            previous = start
        continuous_ms = longest_run * 20
        periodicity = float(np.median(periodicities)) if periodicities else 0.0
        pause_ratio = 1.0 - float(vad.get('speech_ms', 0) or 0) / max(1.0, float(last - first if boundaries else duration))
        transcript_text = str(transcript).strip()
        readable_words = len(transcript_text.split())
        # Thai normally has no spaces between words. Counting whitespace-delimited
        # words made short, perfectly readable Thai commands look like humming.
        # Character evidence is only used to prevent a false music rejection; it
        # never proves that the transcript matches the audio.
        readable_characters = len(re.findall(r"[A-Za-z0-9\u0E00-\u0E7F]", transcript_text))
        if duration >= 1200 and periodicity >= .72 and voiced_ratio >= .62 and continuous_ms >= 700 and pause_ratio < .3:
            vocal_mode = 'melodic_vocalization'
            vocal_mode_confidence = min(.98, .45 + periodicity * .3 + voiced_ratio * .2 + min(continuous_ms / 4000, .08))
            vocal_evidence = ['sustained_periodicity', 'continuous_voicing', 'low_pause_ratio']
            if readable_characters >= 4:
                # Lyrics and expressive tonal speech can also be periodic.
                vocal_mode = 'uncertain'
                vocal_mode_confidence = min(vocal_mode_confidence, .69)
                vocal_evidence.append('readable_transcript_conflict')
        elif verified and readable_characters >= 1:
            vocal_mode = 'speech'
            vocal_mode_confidence = .9 if readable_characters >= 4 else .76
            vocal_evidence = ['verified_vad', 'readable_transcript']
        elif verified:
            vocal_evidence = ['verified_vad', 'no_reliable_transcript']
        if verified:
            speech_seconds = max(.001, float(vad.get('speech_ms', duration)) / 1000)
            syllables_per_second = max(0.0, len(str(transcript).replace(' ', '')) / speech_seconds)
            if rms < .012:
                delivery.append('soft_delivery')
            elif rms > .08 and clipping < .01:
                delivery.append('strong_delivery')
            if boundaries and last - first >= 1500 and pause_ratio >= .32:
                delivery.append('deliberate_or_hesitant_pacing')
            if syllables_per_second >= 8:
                delivery.append('rapid_delivery')
    affect = affective_delivery(delivery) if verified and clipping < .01 else {
        'label': 'undetermined', 'confidence': 0.0, 'evidence': []}
    return {'available': True, 'scope': 'captured_processed_microphone_not_raw_device',
        'duration_ms': round(duration), 'speech_rms_dbfs': round(20 * np.log10(max(rms, 1e-8)), 1),
        'peak_dbfs': round(20 * np.log10(max(float(np.max(np.abs(samples))), 1e-8)), 1),
        'clipping_ratio': round(clipping, 5), 'warnings': warnings,
        'boundary_assessment': 'possible_truncation_not_proven' if boundaries else 'unavailable',
        'delivery_cues': list(dict.fromkeys(delivery)), 'pitch_contour': pitch_contour,
        'vocal_mode': vocal_mode, 'vocal_mode_confidence': round(vocal_mode_confidence, 3),
        'vocal_mode_evidence': vocal_evidence,
        'affective_delivery': affect,
        'emotion': 'unknown', 'emotion_is_verified': False,
        'aec_acoustically_verified': False}


class VoiceObservations:
    """One-use, transcript-bound observations. No audio or durable mood profile."""
    def __init__(self):
        self.items = OrderedDict()

    def issue(self, text, report):
        now = time.monotonic()
        self.items = OrderedDict((k, v) for k, v in self.items.items() if now - v[0] <= 60)
        while len(self.items) >= 64:
            self.items.popitem(last=False)
        token = secrets.token_urlsafe(24)
        self.items[token] = (now, hashlib.sha256(text.strip().encode()).digest(), {
            'delivery_cues': report['delivery_cues'], 'quality_warnings': report['warnings'],
            'vocal_mode': report.get('vocal_mode', 'uncertain'),
            'affective_delivery': report.get('affective_delivery', {'label': 'undetermined', 'confidence': 0, 'evidence': []}),
            'emotion': 'unknown', 'source': 'local_captured_audio_heuristics'})
        return token

    def consume(self, token, text):
        if not isinstance(token, str):
            return None
        value = self.items.pop(token, None)
        if not value or not 0 <= time.monotonic() - value[0] <= 60:
            return None
        return value[2] if value[1] == hashlib.sha256(text.strip().encode()).digest() else None


voice_observations = VoiceObservations()
