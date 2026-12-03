const assert = require('node:assert/strict');
const test = require('node:test');
const { parseAppNames, closeAllUserApps } = require('./close-all-apps');

test('filters assistant and system apps and deduplicates targets', () => {
  assert.deepEqual(parseAppNames('NIVA, Finder, Google Chrome, Code, Code, System Settings'), ['Google Chrome', 'Code']);
});

test('requests graceful quit and verifies all observed apps closed', async () => {
  const calls = [];
  const responses = ['NIVA, Finder, Google Chrome, Code', 'NIVA, Finder'];
  const result = await closeAllUserApps(async script => {
    calls.push(script);
    return script.includes('get name') ? responses.shift() : '';
  });
  assert.equal(result.passed, true);
  assert.ok(calls.some(script => /Google Chrome/.test(script) && /quit/.test(script)));
  assert.ok(calls.some(script => /Code/.test(script) && /quit/.test(script)));
  assert.ok(calls.every(script => !/application "NIVA" to quit/.test(script)));
});

test('reports an app that remains open instead of claiming completion', async () => {
  const responses = ['NIVA, Finder, Code', 'NIVA, Finder, Code'];
  const result = await closeAllUserApps(async script => script.includes('get name') ? responses.shift() : '');
  assert.equal(result.passed, false);
  assert.deepEqual(result.remaining, ['Code']);
});
