const assert = require('node:assert/strict');
const test = require('node:test');
const { composeAssistantSnapshot, briefingText } = require('./assistant-snapshot');

test('assistant snapshot connects bounded evidence without exposing full paths', () => {
  const now = Date.parse('2026-10-31T03:00:00Z');
  const snapshot = composeAssistantSnapshot({
    routine: { currentApp: 'Code', memory: { frequentApps: [{ appName: 'Code', activeDays: 3 }] } },
    reminders: [{ status: 'pending', message: 'ส่งงาน', dueAt: now + 1000 }],
    plans: [{ status: 'planned', title: 'ตรวจระบบ', startAt: now + 2000, endAt: now + 3000 }],
    desktop: { available: true, appName: 'Code', projectEvidence: [{ source: 'terminal_cwd', path: '/Users/ice/secret/niva' }] },
  }, now);
  assert.equal(snapshot.work.currentProject.label, 'niva');
  assert.doesNotMatch(JSON.stringify(snapshot), /Users\/ice\/secret/);
  assert.match(briefingText(snapshot), /ส่งงาน/);
});

test('assistant snapshot states limitations when evidence is absent', () => {
  const snapshot = composeAssistantSnapshot({ routine: null }, 0);
  assert.equal(snapshot.work.currentProject, null);
  assert.equal(snapshot.privacy.durableRawCommandsStored, false);
  assert.ok(snapshot.limitations.length >= 3);
});
