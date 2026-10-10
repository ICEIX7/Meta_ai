import test from 'node:test';
import assert from 'node:assert/strict';
import { decideVoiceSubmission, shouldRequestVoiceRepeat } from '../lib/voice-policy.ts';

const valid = { text: 'Open Chrome 123', confidence: 0.9, vad: { verified: true, speech: true } };
test('repeat requires verified sustained speech, never silence or missing VAD', () => {
  const unclear = { ...valid, confidence: 0.4, vad: { verified: true, speech: true, speech_ms: 600 } };
  assert.equal(shouldRequestVoiceRepeat(unclear), true);
  for (const patch of [{ no_speech: true }, { vad: undefined }, { vad: { verified: false, speech: true, speech_ms: 600 } },
    { vad: { verified: true, speech: false, speech_ms: 600 } }]) {
    assert.equal(shouldRequestVoiceRepeat({ ...unclear, ...patch }), false);
  }
  assert.equal(shouldRequestVoiceRepeat({ ...unclear, text: '', confidence: undefined }), true);
});
test('backend decision owns threshold and verified short speech can request a repeat', () => {
  const short = { ...valid, text: 'หยุด', confidence: 0.7, vad: { verified: true, speech: true, speech_ms: 256 } };
  assert.equal(shouldRequestVoiceRepeat({ ...short, voice_decision: 'repeat' }), true);
  assert.equal(decideVoiceSubmission({ ...short, voice_decision: 'repeat' }, true), 'discard');
  assert.equal(shouldRequestVoiceRepeat({ ...short, voice_decision: 'discard' }), false);
  assert.equal(decideVoiceSubmission({ ...valid, voice_decision: 'accept' }, true), 'send');
  assert.equal(decideVoiceSubmission({ ...valid, voice_decision: 'accept', vad: undefined }, true), 'discard');
  assert.equal(decideVoiceSubmission({ ...valid, confidence: NaN }, true), 'discard');
});
test('unusual names are preserved when evidence is reliable', () => {
  for (const text of ['Mirrr Ft. BLVCKHEART', 'ขึ้นใจ 3am call', 'ESP32 MQTT']) {
    const evidence = { ...valid, text, vad: { verified: true, speech: true, speech_ms: 600 } };
    assert.equal(shouldRequestVoiceRepeat(evidence), false);
    assert.equal(decideVoiceSubmission(evidence, true), 'send');
  }
});
test('silence and missing evidence never become a draft or command', () => {
  for (const patch of [{ no_speech: true }, { vad: undefined }, { vad: { verified: true, speech: false } },
    { needs_confirmation: true }, { confidence: 0.4 }, { confidence: undefined }, { text: '' }]) {
    assert.equal(decideVoiceSubmission({ ...valid, ...patch }, true), 'discard');
    assert.equal(decideVoiceSubmission({ ...valid, ...patch }, false), 'discard');
  }
});
test('English and numbers require the same evidence as Thai', () => {
  for (const text of ['12345', 'Open Chrome', 'นีว่า เปิดเพลง']) {
    assert.equal(decideVoiceSubmission({ ...valid, text }, false), 'draft');
    assert.equal(decideVoiceSubmission({ ...valid, text }, true), 'send');
  }
});
