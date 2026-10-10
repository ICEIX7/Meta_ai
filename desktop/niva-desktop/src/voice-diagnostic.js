function safeVoiceDiagnostic(payload = {}) {
  const stage = String(payload.stage || 'unknown').slice(0, 80);
  const entry = { at: new Date().toISOString(), stage };
  if (stage === 'asr.decision') {
    try {
      const details = JSON.parse(String(payload.detail || '{}'));
      entry.provider = String(details.provider || '').slice(0, 40);
      entry.decision = ['discard', 'draft', 'send'].includes(details.decision) ? details.decision : 'discard';
      if (Number.isFinite(details.confidence)) entry.confidence = details.confidence;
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
