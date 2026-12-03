import test from 'node:test';
import assert from 'node:assert/strict';
import { authorizeContextScope, revokeContextConsent } from '../lib/context-consent.ts';

test('consent is remembered only for the approved chat, providers, sources and workspace', () => {
  revokeContextConsent();
  const scope = { chat: 'a', providers: ['local', 'cloud'], sources: { foreground: true, inventory: false }, workspace: '/work/a', documentApp: 'auto' };
  let prompts = 0;
  const approve = () => { prompts++; return true; };
  assert.equal(authorizeContextScope(scope, approve), true);
  assert.equal(authorizeContextScope({ ...scope, providers: ['cloud', 'local'] }, approve), true);
  assert.equal(prompts, 1);
  for (const patch of [{ chat: 'b' }, { providers: ['other'] }, { sources: { foreground: true, inventory: true } }, { workspace: '/work/b' }]) {
    assert.equal(authorizeContextScope({ ...scope, ...patch }, () => false), false);
  }
  revokeContextConsent();
  assert.equal(authorizeContextScope(scope, () => false), false);
});

test('declining never creates an implicit grant', () => {
  revokeContextConsent();
  const scope = { chat: 'a', providers: ['cloud'], sources: {} };
  assert.equal(authorizeContextScope(scope, () => false), false);
  assert.equal(authorizeContextScope(scope, () => false), false);
});
