import test from 'node:test';
import assert from 'node:assert/strict';
import { backendBaseUrl, pairingHeaders, reportBackendStatus, backendUnauthorizedEvent } from '../lib/backend-connection.ts';

test('only authentication failures request re-pairing', () => {
  const previous = globalThis.window;
  const events = [];
  try {
    globalThis.window = { dispatchEvent: event => events.push(event.type) };
    for (const status of [200, 400, 403, 500]) reportBackendStatus(status);
    assert.deepEqual(events, []);
    reportBackendStatus(401);
    assert.deepEqual(events, [backendUnauthorizedEvent]);
  } finally {
    if (previous === undefined) delete globalThis.window;
    else globalThis.window = previous;
  }
});

test('renderer uses the actual desktop backend port and does not leak tokens to remote hosts', async () => {
  const previous = globalThis.window;
  try {
    globalThis.window = { nivaDesktop: { backendUrl: async () => 'http://127.0.0.1:8007/' },
      sessionStorage: { getItem: () => 'paired-test-token' } };
    assert.equal(await backendBaseUrl(), 'http://127.0.0.1:8007');
    assert.deepEqual(pairingHeaders(await backendBaseUrl()), { 'X-NIVA-API-Token': 'paired-test-token' });
    assert.deepEqual(pairingHeaders('https://evil.example'), {});
    globalThis.window.nivaDesktop.backendUrl = async () => 'http://127.0.0.1.evil.example:8000';
    await assert.rejects(backendBaseUrl(), /loopback/);
  } finally {
    if (previous === undefined) delete globalThis.window;
    else globalThis.window = previous;
  }
});
