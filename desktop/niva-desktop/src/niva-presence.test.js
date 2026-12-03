const test = require('node:test');
const assert = require('node:assert/strict');
const { NivaPresence } = require('./niva-presence');

test('reports away only from fresh visible-camera evidence', () => {
  let now = 1_000;
  const presence = new NivaPresence({ now: () => now });
  presence.observeCamera(false);
  assert.equal(presence.snapshot({ backgroundEnabled: true }).mode, 'away');
  now += 46_000;
  assert.notEqual(presence.snapshot({ backgroundEnabled: true }).mode, 'away');
});

test('recognizes sustained foreground focus without claiming exact activity', () => {
  let now = 1_000;
  const presence = new NivaPresence({ now: () => now, focusAfterMs: 10_000 });
  presence.observeForeground({ available: true, appName: 'Code', projectEvidence: [] });
  now += 11_000;
  presence.observeForeground({ available: true, appName: 'Code', projectEvidence: [] });
  const snapshot = presence.snapshot({ backgroundEnabled: true });
  assert.equal(snapshot.mode, 'focused');
  assert.match(snapshot.receipt.inferences[0].claim, /อาจ/);
});

test('honors attention policy and explains suppression', () => {
  const presence = new NivaPresence({ now: () => 10_000 });
  presence.noteInteraction('voice');
  const snapshot = presence.snapshot({ backgroundEnabled: true, speechMuted: true });
  assert.equal(snapshot.attention.canSpeak, false);
  assert.equal(snapshot.attention.suppressionReason, 'speech_muted');
});

test('never stores raw camera or microphone data in receipt', () => {
  const presence = new NivaPresence({ now: () => 10_000 });
  presence.observeCamera(true);
  const receipt = presence.snapshot({ backgroundEnabled: true }).receipt;
  assert.equal(receipt.rawCameraStored, false);
  assert.equal(receipt.rawMicrophoneStored, false);
});

test('fresh owner interaction takes priority over disabled ambient context', () => {
  const presence = new NivaPresence({ now: () => 10_000 });
  presence.noteInteraction('chat');
  const snapshot = presence.snapshot({ backgroundEnabled: true, contextAwareness: false });
  assert.equal(snapshot.mode, 'available');
});
