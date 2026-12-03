const test = require('node:test');
const assert = require('node:assert/strict');
const { inspectDocumentContext } = require('./document-context');

test('disabled and unsupported app reads never touch the OS', async () => {
  const run = () => assert.fail('Unexpected OS access');
  assert.equal((await inspectDocumentContext(run, 'TextEdit', () => false)).available, false);
  assert.equal((await inspectDocumentContext(run, '1Password')).available, false);
});

test('accessibility content is bounded and does not claim full document coverage', async () => {
  const value = await inspectDocumentContext(async script => {
    assert.match(script, /AXTextArea/);
    assert.doesNotMatch(script, /AXSecureTextField/);
    return 'Draft\x1f' + 'x'.repeat(20000);
  }, 'TextEdit');
  assert.equal(value.available, true);
  assert.equal(value.text.length, 12000);
  assert.match(value.coverage, /not_full_document/);
});

test('permission failure, revocation and secret titles return no excerpt', async () => {
  const denied = await inspectDocumentContext(async () => { throw new Error('permission denied'); }, 'TextEdit');
  assert.equal(denied.available, false);
  let enabled = true;
  const revoked = await inspectDocumentContext(async () => { enabled = false; return 'Draft\x1fprivate'; }, 'Notes', () => enabled);
  assert.equal(revoked.text, undefined);
  assert.equal((await inspectDocumentContext(async () => 'Passwords\x1fsecret', 'Notes')).text, undefined);
});

test('ordinary applications outside the document allowlist expose bounded excerpts', async () => {
  const result = await inspectDocumentContext(async script => {
    assert.ok(script.indexOf('Sensitive window') < script.indexOf('entire contents'));
    return 'Blender project\x1fScene objects';
  }, 'Blender');
  assert.equal(result.appName, 'Blender');
  assert.equal(result.text, 'Scene objects');
  assert.equal(result.available, true);
});
