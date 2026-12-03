import test from 'node:test';
import assert from 'node:assert/strict';
import { hasVerifiedSpeech, canResumeQueuedVoice, confirmsVoiceRepeat, decideVoiceSubmission, shouldRequestVoiceRepeat, voiceCaptureThreshold, VOICE_ECHO_TAIL_MS, VOICE_END_PAUSE_SECONDS } from '../lib/voice-policy.ts';
import { voiceReviewCommand, canContinueVoiceTurn, microphoneFrameMetrics, VOICE_ONSET_SECONDS, voiceEndPauseSeconds } from '../lib/voice-policy.ts';
import { adaptCaptureNoiseFloor, shouldRetainVoiceReview, voiceFollowupDeadline } from '../lib/voice-policy.ts';
import { refreshVoiceRepeatCandidate } from '../lib/voice-policy.ts';
import { shouldPauseAmbientCapture } from '../lib/voice-policy.ts';
import { canAutoContinueVoiceReview, preferredReversibleVoiceText } from '../lib/voice-policy.ts';

test('ambient audio cannot cancel a response that is still being generated', () => {
  assert.equal(shouldPauseAmbientCapture(true, false), true);
  assert.equal(shouldPauseAmbientCapture(true, true), false);
  assert.equal(shouldPauseAmbientCapture(false, false), false);
});

test('quiet speech starts below the old fixed energy floor without accepting silence', () => {
  assert.ok(voiceCaptureThreshold(0.001, false) < 0.004);
  assert.ok(voiceCaptureThreshold(0.001, true) < 0.003);
  assert.ok(voiceCaptureThreshold(0, false) <= 0.0012);
  assert.ok(voiceCaptureThreshold(0, false) > 0);
  assert.equal(decideVoiceSubmission({ text: 'hello', vad: { verified: true, speech: false } }, true), 'discard');
});

test('background noise adapts only from very low probability verified non-speech', () => {
  const rejected = { text: '', vad: { verified: true, speech: false, peak_probability: 0.1 } };
  assert.equal(adaptCaptureNoiseFloor(0.003, 0.012, rejected), 0.012);
  for (const vad of [undefined, { verified: false, speech: false, peak_probability: 0.1 },
    { verified: true, speech: true, peak_probability: 0.1 },
    { verified: true, speech: false, peak_probability: 0.5 },
    { verified: true, speech: false }, { verified: true, speech: false, peak_probability: NaN }]) {
    assert.equal(adaptCaptureNoiseFloor(0.003, 0.012, { text: '', vad }), 0.003);
  }
  assert.equal(adaptCaptureNoiseFloor(0.003, NaN, rejected), 0.003);
  assert.equal(adaptCaptureNoiseFloor(0.003, 1, rejected), 0.05);
});

test('a new clear utterance replaces pending review instead of requiring keyboard intervention', () => {
  const candidate = { text: 'ชื่อไม่ชัด', at: 1000 };
  const clear = { text: 'เปิดเพลง Lost Stars', voice_decision: 'accept', vad: { verified: true, speech: true } };
  assert.equal(shouldRetainVoiceReview(clear, candidate, 2000), false);
  assert.equal(shouldRetainVoiceReview({ ...clear, voice_decision: 'repeat' }, candidate, 2000), true);
  assert.equal(shouldRetainVoiceReview({ ...clear, voice_decision: 'repeat' }, candidate, 62000), false);
  assert.equal(shouldRetainVoiceReview(clear, null, 2000), false);
});

test('accepted wake commands and long replies can reopen followup without arming ambient speech', () => {
  assert.equal(voiceFollowupDeadline(100000, 0, true, true, 30000), 130000);
  assert.equal(voiceFollowupDeadline(100000, 50000, true, true, 30000), 130000);
  assert.equal(voiceFollowupDeadline(100000, 50000, true, false, 30000), 50000);
  assert.equal(voiceFollowupDeadline(100000, 50000, false, true, 30000), 50000);
});

test('overlap cannot bypass submission through an exact repeated transcript', () => {
  for (const overlap of [{ verified: true, detected: true }, { verified: false, detected: null }]) {
    const evidence = { text: 'เปิดเพลง', overlap, voice_decision: 'accept', vad: { verified: true, speech: true } };
    assert.equal(decideVoiceSubmission(evidence, true), 'discard');
    assert.equal(confirmsVoiceRepeat(evidence, { text: evidence.text, at: 1000 }, 2000), false);
    assert.equal(voiceReviewCommand({ ...evidence, text: 'ส่งเลย' }, { text: evidence.text, at: 1000 }, 2000), null);
  }
  assert.equal(shouldRequestVoiceRepeat({ text: '', voice_decision: 'repeat', vad: { verified: true, speech: true } }), true);
});

test('backend-reviewed near-field overlap can submit while unreviewed overlap stays blocked', () => {
  const evidence = { text: 'นีว่าหยุดพูด', overlap: { verified: true, detected: true, review_passed: true },
    voice_decision: 'accept', vad: { verified: true, speech: true } };
  assert.equal(decideVoiceSubmission(evidence, true), 'send');
  assert.equal(confirmsVoiceRepeat(evidence, { text: evidence.text, at: 1000 }, 2000), true);
});

test('short speech ends sooner while longer utterances keep natural pauses', () => {
  assert.equal(voiceEndPauseSeconds(1), 1.25);
  assert.equal(voiceEndPauseSeconds(1,true), 0.65);
  assert.equal(voiceEndPauseSeconds(5), VOICE_END_PAUSE_SECONDS);
  assert.ok(voiceEndPauseSeconds(1) < VOICE_END_PAUSE_SECONDS);
});

test('pending transcript can be confirmed or discarded by verified speech without a keyboard', () => {
  const candidate = { text: 'ชื่อเพลงแปลก', at: 1000 };
  const evidence = { text: 'ถูกแล้ว ส่งเลยค่ะ', voice_decision: 'accept', vad: { verified: true, speech: true } };
  assert.equal(voiceReviewCommand(evidence, candidate, 2000), 'send');
  assert.equal(voiceReviewCommand({ ...evidence, text: 'ถูกแล้ว' }, candidate, 2000), 'confirm');
  assert.equal(voiceReviewCommand({ ...evidence, text: 'ทิ้งข้อความ' }, candidate, 2000), 'discard');
  assert.equal(voiceReviewCommand({ ...evidence, text: 'เปิดเพลงใหม่' }, candidate, 2000), null);
  for (const patch of [{ no_speech: true }, { voice_decision: 'repeat' }, { vad: undefined }]) {
    assert.equal(voiceReviewCommand({ ...evidence, ...patch }, candidate, 2000), null);
  }
  assert.equal(voiceReviewCommand(evidence, candidate, 61001), null);
  assert.equal(voiceReviewCommand(evidence, null, 2000), null);
});

test('quick continuation replaces only a pending turn in the same conversation', () => {
  const pending = { at: 1000, voiceEpoch: 2, chatEpoch: 3 };
  const current = { now: 2000, voiceEpoch: 2, chatEpoch: 3, busy: true };
  assert.equal(canContinueVoiceTurn(pending, current), true);
  for (const patch of [{ now: 3001 }, { now: 999 }, { busy: false }, { voiceEpoch: 3 }, { chatEpoch: 4 }]) {
    assert.equal(canContinueVoiceTurn(pending, { ...current, ...patch }), false);
  }
  assert.ok(VOICE_END_PAUSE_SECONDS >= 1.5);
});

test('microphone removes DC offsets without inventing speech energy', () => {
  assert.deepEqual(microphoneFrameMetrics(new Float32Array()), { rms: 0, peak: 0 });
  assert.deepEqual(microphoneFrameMetrics(new Float32Array(2048).fill(0.25)), { rms: 0, peak: 0 });
  const frame = Float32Array.from({ length: 2048 }, (_, i) => 0.2 + 0.01 * Math.sin(i * 0.2));
  const metrics = microphoneFrameMetrics(frame);
  assert.ok(metrics.rms > 0.006 && metrics.rms < 0.008);
  assert.ok(metrics.peak < 0.011);
});

test('soft speech can start capture while noise still raises the threshold', () => {
  assert.ok(voiceCaptureThreshold(0.002, false) <= 0.005);
  assert.ok(voiceCaptureThreshold(0.02, false) > voiceCaptureThreshold(0.003, false));
  assert.ok(voiceCaptureThreshold(0.02, false) <= 0.018);
  assert.ok(VOICE_ONSET_SECONDS >= 0.06);
});

test('unverified browser guesses are not speech evidence', () => {
  assert.equal(hasVerifiedSpeech(null), false);
  assert.equal(hasVerifiedSpeech({ text: 'Yeah' }), false);
  assert.equal(hasVerifiedSpeech({ text: 'Yeah', vad: { verified: true, speech: false } }), false);
  assert.equal(hasVerifiedSpeech({ text: 'เปิดเพลง', vad: { verified: true, speech: true } }), true);
});

test('queued speech resumes only while fresh and in the original listening conversation', () => {
  const queued = { at: 1000, voiceEpoch: 2, chatEpoch: 3 };
  const current = { now: 2000, voiceEpoch: 2, chatEpoch: 3, listening: true, guardUntil: 0 };
  assert.equal(canResumeQueuedVoice(queued, current), true);
  for (const patch of [{ now: 16001 }, { now: 999 }, { voiceEpoch: 4 }, { chatEpoch: 4 }, { listening: false }, { guardUntil: 3000 }]) {
    assert.equal(canResumeQueuedVoice(queued, { ...current, ...patch }), false);
  }
});

test('capture preserves soft continuation and natural pauses without long post-TTS blocking', () => {
  assert.ok(voiceCaptureThreshold(0.003, true) < voiceCaptureThreshold(0.003, false));
  assert.ok(voiceCaptureThreshold(0.02, false) > voiceCaptureThreshold(0.003, false));
  assert.ok(Number.isFinite(voiceCaptureThreshold(NaN, false)));
  assert.ok(VOICE_END_PAUSE_SECONDS >= 1);
  assert.ok(VOICE_ECHO_TAIL_MS > 0 && VOICE_ECHO_TAIL_MS <= 700);
});

const valid = { text: 'Open Chrome 123', confidence: 0.9, vad: { verified: true, speech: true } };
test('two matching unclear utterances confirm exact words without correcting names', () => {
  const evidence = {...valid, text:'Mirrr BLVCKHEART 123', confidence:0.3, needs_confirmation:true, voice_decision:'repeat'};
  assert.equal(confirmsVoiceRepeat(evidence, {text:evidence.text, at:1000}, 5000), true);
  assert.equal(confirmsVoiceRepeat({...evidence, text:'Mirror BLACKHEART 123'}, {text:evidence.text, at:1000}, 5000), false);
});
test('repeat confirmation never bypasses silence, missing VAD, expiry or hard discard', () => {
  const candidate = {text:valid.text, at:1000};
  for (const patch of [{no_speech:true}, {vad:undefined}, {vad:{verified:true,speech:false}}, {voice_decision:'discard'}, {text:''}]) {
    assert.equal(confirmsVoiceRepeat({...valid,...patch}, candidate, 5000), false);
  }
  assert.equal(confirmsVoiceRepeat(valid,candidate,61001), false);
  assert.equal(confirmsVoiceRepeat(valid,null,5000), false);
});
test('repeat comparison tolerates whitespace only, not changed numbers or punctuation', () => {
  assert.equal(confirmsVoiceRepeat({...valid,text:'  ESP32   MQTT '}, {text:'ESP32 MQTT',at:1000},5000),true);
  assert.equal(confirmsVoiceRepeat({...valid,text:'12346'}, {text:'12345',at:1000},5000),false);
});
test('repeat comparison ignores only wake words around an otherwise exact command', () => {
  assert.equal(confirmsVoiceRepeat({...valid,text:'นีว่า เปิดเพลง AirDrop นีว่า'}, {text:'เปิดเพลง AirDrop',at:1000},5000),true);
  assert.equal(confirmsVoiceRepeat({...valid,text:'NIVA เปิดเพลง AirDrop'}, {text:'เปิดเพลง AirDrop นี่ว่า',at:1000},5000),true);
  assert.equal(confirmsVoiceRepeat({...valid,text:'นีว่า เปิดเพลง Adobe'}, {text:'นีว่า เปิดเพลง AirDrop นีว่า',at:1000},5000),false);
});
test('a different unclear repeat refreshes review and still requires another matching pass', () => {
  const candidate = {text:'นีว่า เปิดเพลง Adobe นีว่า',at:1000};
  const evidence = {...valid,text:'นีว่า เปิดเพลง AirDrop นีว่า',voice_decision:'repeat'};
  const refreshed = refreshVoiceRepeatCandidate(evidence,candidate,5000);
  assert.deepEqual(refreshed,{text:evidence.text,at:5000});
  assert.equal(confirmsVoiceRepeat(evidence,candidate,5000),false);
  assert.equal(confirmsVoiceRepeat(evidence,refreshed,6000),true);
  assert.equal(refreshVoiceRepeatCandidate({...evidence,voice_decision:'discard'},candidate,5000),candidate);
});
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
test('reversible music spelling disagreements continue without blocking review', () => {
  const evidence = {
    text: 'นีว่าเปิดเพลงตั้งยูนิดส์',
    voice_decision: 'repeat',
    needs_confirmation: true,
    vad: { verified: true, speech: true },
    overlap: { verified: true, detected: false },
    candidates: [
      { provider: 'local', text: 'นีว่าเปิดเพลงแต้งยูนิกซ์' },
      { provider: 'whisper', text: 'นีว่าเปิดเพลง Thank you next' },
    ],
  };
  assert.equal(canAutoContinueVoiceReview(evidence), true);
  assert.equal(shouldRequestVoiceRepeat(evidence), false);
  assert.equal(decideVoiceSubmission(evidence, true), 'send');
  assert.equal(preferredReversibleVoiceText(evidence), 'นีว่าเปิดเพลง Thank you next');
});
test('dangerous or numeric disagreements still require review', () => {
  for (const text of ['นีว่าลบเพลงนี้', 'นีว่าซื้อเพลง 2 เพลง', 'นีว่าอย่าเปิดเพลงนี้', 'นีว่าส่งข้อความหาไอซ์', 'นีว่าปิดโปรแกรม']) {
    const evidence = { text, voice_decision: 'repeat', needs_confirmation: true,
      vad: { verified: true, speech: true }, candidates: [{ provider: 'other', text }] };
    assert.equal(canAutoContinueVoiceReview(evidence), false);
    assert.equal(decideVoiceSubmission(evidence, true), 'discard');
  }
});
test('search, opening apps, and conversation do not repeatedly block on spelling', () => {
  for (const candidates of [
    ['นีว่าหาข้อมูล PCB ให้หน่อย', 'นีว่าค้นหาข้อมูล PCB ให้หน่อย'],
    ['นีว่าเปิด Google Chrome', 'นีว่าเปิดกูเกิลโครม'],
    ['วันนี้เหนื่อยจังเลย', 'วันนี้เหนื่อยจัง'],
  ]) {
    const evidence = { text: candidates[0], voice_decision: 'repeat', needs_confirmation: true,
      vad: { verified: true, speech: true }, candidates: candidates.slice(1).map((text) => ({ provider: 'other', text })) };
    assert.equal(canAutoContinueVoiceReview(evidence), true);
    assert.equal(shouldRequestVoiceRepeat(evidence), false);
    assert.equal(decideVoiceSubmission(evidence, true), 'send');
  }
});
test('different low-risk intent classes do not silently choose an action', () => {
  const evidence = { text: 'นีว่าเปิด Google Chrome', voice_decision: 'repeat', needs_confirmation: true,
    vad: { verified: true, speech: true }, candidates: [{ provider: 'other', text: 'นีว่าหาข้อมูล Google Chrome' }] };
  assert.equal(canAutoContinueVoiceReview(evidence), false);
  assert.equal(decideVoiceSubmission(evidence, true), 'discard');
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
