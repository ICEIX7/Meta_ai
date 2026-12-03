const test = require('node:test');
const assert = require('node:assert/strict');
const { safeVoiceDiagnostic } = require('./voice-diagnostic');

test('diagnostics omit transcripts and raw audio', () => {
  const entry = safeVoiceDiagnostic({ stage: 'asr.transcript', detail: 'private transcript', audio: 'secret' });
  assert.deepEqual(Object.keys(entry), ['at', 'stage']);
});

test('diagnostics retain only numeric and boolean speech evidence', () => {
  const entry = safeVoiceDiagnostic({ stage: 'asr.decision', detail: JSON.stringify({
    provider: 'whisper', confidence: 0.9, decision: 'send', transcript: 'private',
    vad: { verified: true, speech: true, speech_ms: 900, text: 'private', reason: 'private' },
    overlap: { verified: true, detected: false, text: 'private', reason: 'private' },
  }) });
  assert.equal(entry.decision, 'send');
  assert.equal(entry.quality_score,0.9);
  assert.equal(entry.confidence_is_calibrated,false);
  assert.equal(entry.confidence,undefined);
  assert.equal(entry.vad.speech_ms, 900);
  assert.deepEqual(entry.overlap, { verified: true, detected: false });
  assert.equal(JSON.stringify(entry).includes('private'), false);
});

test('capture diagnostics retain quality but never voice contours, names or content', () => {
  const entry = safeVoiceDiagnostic({stage:'asr.decision', detail:JSON.stringify({audio_quality:{available:true,
    clipping_ratio:.2, speech_rms_dbfs:-35, warnings:['clipped_captured_signal','private name'],
    delivery_cues:['private'], waveform:'private'}})});
  assert.equal(entry.audio_quality.clipping_ratio,.2);
  assert.deepEqual(entry.audio_quality.warnings,['clipped_captured_signal']);
  assert.equal(JSON.stringify(entry).includes('private'),false);
  const processing = safeVoiceDiagnostic({stage:'microphone.processing',detail:JSON.stringify({
    echoCancellationReported:true, acousticVerification:'passed',device:'private'})});
  assert.equal(processing.echoCancellationReported,true);
  assert.equal(processing.acousticVerification,'not_tested');
  assert.equal(processing.device,undefined);
});

test('diagnostics retain only allowlisted rejection categories', () => {
  const safe = safeVoiceDiagnostic({stage:'asr.decision', detail:JSON.stringify({
    rejection_reason:'melodic_vocalization_not_command'})});
  assert.equal(safe.rejection_reason, 'melodic_vocalization_not_command');
  const privateReason = safeVoiceDiagnostic({stage:'asr.decision', detail:JSON.stringify({
    rejection_reason:'the owner said private words'})});
  assert.equal(privateReason.rejection_reason, undefined);
});
