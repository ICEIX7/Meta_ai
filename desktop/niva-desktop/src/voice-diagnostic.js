function safeVoiceDiagnostic(payload = {}) {
  const stage = String(payload.stage || 'unknown').slice(0, 80);
  const entry = { at: new Date().toISOString(), stage };
  if (stage === 'microphone.processing') {
    try {
      const details = JSON.parse(String(payload.detail || '{}'));
      for (const key of ['echoCancellationReported','noiseSuppressionReported','automaticGainReported']) {
        entry[key] = details[key] === true;
      }
      entry.acousticVerification = 'not_tested';
    } catch { entry.acousticVerification = 'not_tested'; }
  }
  if (stage === 'asr.decision') {
    try {
      const details = JSON.parse(String(payload.detail || '{}'));
      entry.provider = String(details.provider || '').slice(0, 40);
      entry.decision = ['discard', 'draft', 'send'].includes(details.decision) ? details.decision : 'discard';
      const quality = details.quality_score ?? details.confidence;
      if (Number.isFinite(quality)) entry.quality_score = quality;
      entry.confidence_is_calibrated = false;
      const safeReasons = new Set([
        'no_speech_detected', 'background_dominated_audio', 'overlapping_speech',
        'overlap_detector_unavailable', 'melodic_vocalization_not_command',
        'weak_speech_with_ambiguous_text', 'asr_material_disagreement',
        'local_asr_disagreement_or_review_unavailable', 'severely_clipped_capture',
      ]);
      if (safeReasons.has(details.rejection_reason)) entry.rejection_reason = details.rejection_reason;
      if (details.audio_quality?.available === true) {
        entry.audio_quality = {};
        for (const key of ['clipping_ratio','speech_rms_dbfs','peak_dbfs']) {
          if (Number.isFinite(details.audio_quality[key])) entry.audio_quality[key] = details.audio_quality[key];
        }
        entry.audio_quality.warnings = (Array.isArray(details.audio_quality.warnings) ? details.audio_quality.warnings : [])
          .filter(item => ['quiet_captured_speech','clipped_captured_signal','possible_missing_onset','possible_missing_ending'].includes(item));
      }
      if (Number.isFinite(details.elapsed_ms)) entry.elapsed_ms = Math.max(0, Math.round(details.elapsed_ms));
      if (details.overlap && typeof details.overlap === 'object') {
        entry.overlap = {};
        for (const key of ['verified', 'detected']) {
          if (typeof details.overlap[key] === 'boolean') entry.overlap[key] = details.overlap[key];
        }
      }
      if (details.vad && typeof details.vad === 'object') {
        entry.vad = {};
        for (const key of ['verified', 'speech', 'speech_ms', 'duration_ms', 'longest_speech_ms', 'peak_probability']) {
          const value = details.vad[key];
          if (typeof value === 'boolean' || (typeof value === 'number' && Number.isFinite(value))) entry.vad[key] = value;
        }
      }
    } catch { entry.decision = 'discard'; }
  }
  // Transcripts, synthesized replies, file paths and audio never enter logs.
  return entry;
}

module.exports = { safeVoiceDiagnostic };
