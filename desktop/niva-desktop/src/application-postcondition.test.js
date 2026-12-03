const test = require('node:test');
const assert = require('node:assert/strict');
const {verifyApplicationState} = require('./application-postcondition');
const {verifyVolumeState} = require('./application-postcondition');
test('open/close only succeeds after observing the requested app state', async () => {
  let count = 0;
  const proof = await verifyApplicationState('Calculator', true, async script => {
    assert.equal(script, 'return application "Calculator" is running');
    return ++count === 1 ? 'false' : 'true';
  }, async()=>{});
  assert.equal(count, 2); assert.equal(proof.passed,true);
  assert.equal((await verifyApplicationState('Safari',false,async()=> 'true',async()=>{})).passed,false);
});
test('unreadable state is not successful execution', async () => {
  await assert.rejects(verifyApplicationState('Safari',true,async()=> 'unknown'), /could not be verified/);
});
test('volume needs an actual finite matching readback', () => {
  assert.equal(verifyVolumeState(30,30).passed,true);
  assert.equal(verifyVolumeState(30,70).passed,false);
  assert.equal(verifyVolumeState(30,NaN).passed,false);
});
