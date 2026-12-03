"""Text disagreement is evidence of uncertainty, never evidence of a correction."""
from difflib import SequenceMatcher
import re
import unicodedata


def comparable_transcript(text: str) -> str:
    """Ignore presentation only, preserving names, numbers and internal punctuation."""
    from app.voice.code_switch import comparable_code_switch
    return comparable_code_switch(" ".join(unicodedata.normalize("NFC", text).split()))


def assess_candidates(candidates: list[dict], selected: str) -> dict:
    spans = []
    for candidate in candidates:
        alternative = candidate["text"]
        if comparable_transcript(alternative) == comparable_transcript(selected):
            continue
        for kind, start, end, other_start, other_end in SequenceMatcher(
            None, selected, alternative, autojunk=False
        ).get_opcodes():
            if kind != "equal":
                spans.append({"start": start, "end": end, "text": selected[start:end],
                              "alternative": alternative[other_start:other_end],
                              "provider": candidate["provider"], "reason": "provider_disagreement"})
    return {"uncertain_spans": spans, "span_units": "unicode_code_points",
            "word_confidence_available": False, "audio_timestamps_available": False,
            "assessment_kind": "text_comparison_not_acoustic_word_confidence",
            "providers_compared": sorted({item["provider"] for item in candidates})}


def edit_distance(left: str, right: str) -> int:
    previous = list(range(len(right) + 1))
    for index, char in enumerate(left, 1):
        current = [index]
        for column, other in enumerate(right, 1):
            current.append(min(current[-1] + 1, previous[column] + 1,
                               previous[column - 1] + (char != other)))
        previous = current
    return previous[-1]


def evaluate_cases(cases: list[dict], *, grouped=True) -> dict:
    if not cases:
        raise ValueError("At least one owner-labelled case is required")
    errors = total = silence = false_submissions = exact = 0
    latencies = []
    for case in cases:
        expected, actual = case["expected"], case["actual"]
        errors += edit_distance(expected, actual)
        total += len(expected)
        exact += expected == actual
        if not expected:
            silence += 1
            false_submissions += case["decision"] == "accept"
        latencies.append(case["latency_ms"])
    latencies.sort()
    from app.voice.critical_words import critical_disagreement
    critical_misses = sum(bool(critical_disagreement(c['expected'], c['actual'])) for c in cases)
    result = {"cases": len(cases), "character_error_rate": errors / max(1, total),
            "exact_match_rate": exact / len(cases), "silence_cases": silence,
            "false_submissions_on_silence": false_submissions,
            "median_latency_ms": latencies[len(latencies) // 2],
            "p95_latency_ms": latencies[min(len(latencies)-1, int((len(latencies)-1)*.95 + .999))],
            "critical_field_error_cases": critical_misses,
            "critical_field_metric": "heuristic_text_fields_not_named_entity_ground_truth",
            "scope": "owner_labelled_replay_not_live_microphone_certification",
            "settings_changed": False, "audio_saved": False}
    if grouped:
        result['conditions'] = {name: evaluate_cases([c for c in cases if c.get('condition', 'unspecified') == name], grouped=False)
            for name in sorted({c.get('condition', 'unspecified') for c in cases})}
    return result


def evaluate_echo(raw_audio, processed_audio, reference_audio, *, far_end_only=False):
    """Controlled replay evidence, not certification from a browser setting."""
    import numpy as np
    from scipy.signal import correlate, correlation_lags
    from app.voice.audio import _decode, prepare_pcm
    if far_end_only is not True:
        raise ValueError('Confirm far-end-only replay with no near-end speech')
    raw, _ = _decode(prepare_pcm(raw_audio))
    processed, _ = _decode(prepare_pcm(processed_audio))
    reference, _ = _decode(prepare_pcm(reference_audio))
    if min(len(raw), len(processed), len(reference)) < 16000 or abs(len(raw)-len(processed)) > 3200:
        raise ValueError('Use matched recordings of at least one second')
    def leakage(signal):
        lags = correlation_lags(len(signal), len(reference))
        corr = correlate(signal, reference, method='fft')
        corr[np.abs(lags) > 32000] = 0
        index = int(np.argmax(np.abs(corr)))
        lag = int(lags[index])
        begin_signal, begin_ref = max(0, lag), max(0, -lag)
        length = min(len(signal)-begin_signal, len(reference)-begin_ref)
        if length < 8000:
            return 0., 0.
        a, b = signal[begin_signal:begin_signal+length], reference[begin_ref:begin_ref+length]
        power = float(np.mean(b*b))
        if power < 1e-7:
            raise ValueError('Reference is too quiet')
        cross = float(np.mean(a*b))
        return abs(cross) / max(float(np.sqrt(np.mean(a*a)*power)), 1e-10), cross*cross/power
    before, before_power = leakage(raw)
    after, after_power = leakage(processed)
    measurable = before >= .3 and before_power > 1e-8
    attenuation = round(float(10*np.log10(before_power/max(after_power, 1e-12))), 1) if measurable else None
    return {'baseline_reference_correlation': round(before, 3), 'processed_reference_correlation': round(after, 3),
        'estimated_reference_attenuation_db': attenuation, 'baseline_measurable': measurable,
        'result': 'reduction_observed_not_certified' if measurable and attenuation >= 6 else 'inconclusive_or_residual_echo',
        'aec_acoustically_verified': False, 'near_end_speech_preservation_tested': False,
        'limitations': 'Requires matched physical recordings; AGC, geometry and separate takes can confound results.',
        'audio_saved': False}
