const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const test = require('node:test');
const { RoutineMemory } = require('./routine-memory');

test('remembers repeated foreground applications without titles or content', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'niva-routine-'));
  const file = path.join(root, 'routine.json');
  const memory = new RoutineMemory(file);
  const dayOne = new Date('2026-10-28T03:00:00Z').getTime();
  const dayTwo = new Date('2026-10-29T03:00:00Z').getTime();
  memory.observe('Visual Studio Code', dayOne);
  memory.observe('Google Chrome', dayOne + 20 * 60_000);
  memory.observe('Visual Studio Code', dayTwo);
  memory.observe('Finder', dayTwo + 30 * 60_000);
  const summary = memory.summary(dayTwo + 31 * 60_000);
  assert.equal(summary.frequentApps[0].appName, 'Visual Studio Code');
  assert.equal(summary.frequentApps[0].activeDays, 2);
  assert.doesNotMatch(fs.readFileSync(file, 'utf8'), /windowTitle|https?:|filename/i);
});

test('ignores NIVA itself and can forget observed routines', () => {
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'niva-routine-'));
  const memory = new RoutineMemory(path.join(root, 'routine.json'));
  const at = new Date('2026-10-28T03:00:00Z').getTime();
  memory.observe('NIVA', at);
  memory.observe('Finder', at + 30 * 60_000);
  assert.equal(memory.summary().frequentApps.length, 0);
  assert.equal(memory.clear().observedDays, 0);
});
