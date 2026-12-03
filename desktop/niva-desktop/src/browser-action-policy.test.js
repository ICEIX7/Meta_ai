const test = require('node:test');
const assert = require('node:assert/strict');
const {browserActionPolicy} = require('./browser-action-policy');

test('system volume has its own run without requiring a browser target', () => {
  assert.deepEqual(browserActionPolicy('system.volume'),{standalone:true,readOnly:false,needsTarget:false});
});

test('browser writes retain pinned-target requirements and effect tracking', () => {
  for (const type of ['browser.click_text','browser.fill','browser.press']) assert.deepEqual(browserActionPolicy(type),{standalone:false,readOnly:false,needsTarget:true});
  assert.deepEqual(browserActionPolicy('browser.presentation_step'),{standalone:true,readOnly:false,needsTarget:false});
  assert.equal(browserActionPolicy('browser.media_pause').readOnly,false);
  assert.equal(browserActionPolicy('browser.inspect_context').readOnly,true);
});
