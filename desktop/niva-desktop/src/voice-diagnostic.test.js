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
  }) });
  assert.equal(entry.decision, 'send');
  assert.equal(entry.vad.speech_ms, 900);
  assert.equal(JSON.stringify(entry).includes('private'), false);
});
