const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { EffectReceipts } = require('./effect-receipts');

test('effects survive restart and object key reordering without recording private arguments', () => {
  const directory = fs.mkdtempSync(path.join(os.tmpdir(), 'niva-receipts-'));
  try {
    new EffectReceipts(directory).claim({run: 'one', input: {a: 'private text', b: 2}});
    assert.throws(() => new EffectReceipts(directory).claim({input: {b: 2, a: 'private text'}, run: 'one'}), /Repeated/);
    assert.equal(fs.readFileSync(path.join(directory, fs.readdirSync(directory)[0]), 'utf8'), 'started\n');
    new EffectReceipts(directory).claim({run: 'two', input: {a: 'private text', b: 2}});
  } finally { fs.rmSync(directory, {recursive: true, force: true}); }
});
