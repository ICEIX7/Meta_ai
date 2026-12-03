const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const {VoiceMediaDuck} = require('./voice-media-duck');

function fixture({multiple=false} = {}) {
  const media = {volume:0.8,muted:false,paused:false,ended:false};
  const location = {href:'https://www.youtube.com/watch?v=abc'};
  let calls = 0;
  const run = async script => {
    calls++;
    if (script.includes('System Events')) return 'Google Chrome';
    if (script.includes('set rows')) return '1\x1f2\x1fhttps://www.youtube.com/watch?v=abc' + (multiple ? '\n1\x1f3\x1fhttps://www.youtube.com/watch?v=abc' : '');
    assert.ok(script.includes('if mode of targetWindow is not "normal"'));
    const match = script.match(/javascript ("[^\n]*")\nend tell$/);
    assert.ok(match);
    return vm.runInNewContext(JSON.parse(match[1]), {location,document:{title:'Music',querySelector:()=>media}});
  };
  return {media,location,duck:new VoiceMediaDuck(run),calls:()=>calls};
}

test('temporarily lowers media and restores the exact previous volume', async () => {
  const env = fixture();
  const start = await env.duck.begin();
  assert.equal(start.ok,true);
  assert.equal(env.media.volume,0.15);
  assert.equal((await env.duck.end(start.lease)).restored,true);
  assert.equal(env.media.volume,0.8);
});

test('manual volume and mute changes are never overwritten by restoration', async () => {
  for (const change of [media=>{media.volume=.4;},media=>{media.muted=true;}]) {
    const env = fixture();
    const {lease} = await env.duck.begin();
    change(env.media);
    const snapshot = {...env.media};
    assert.equal((await env.duck.end(lease)).restored,false);
    assert.deepEqual(env.media,snapshot);
  }
});

test('only the owning lease can restore and a second microphone cannot take it', async () => {
  const env = fixture();
  const {lease} = await env.duck.begin();
  assert.equal((await env.duck.begin()).busy,true);
  const calls = env.calls();
  assert.equal((await env.duck.end('wrong-lease')).ok,false);
  assert.equal(env.calls(),calls);
  assert.equal(env.media.volume,.15);
  await env.duck.end(lease);
  assert.equal(env.media.volume,.8);
});

test('navigation prevents restoration in a different page', async () => {
  const env = fixture();
  const {lease} = await env.duck.begin();
  env.location.href='https://www.youtube.com/watch?v=other';
  assert.equal((await env.duck.end(lease)).restored,undefined);
  assert.equal(env.media.volume,.15);
});

test('ambiguous media is not lowered and quiet media is not raised', async () => {
  const ambiguous = fixture({multiple:true});
  assert.equal((await ambiguous.duck.begin()).ok,false);
  assert.equal(ambiguous.media.volume,.8);
  const quiet = fixture(); quiet.media.volume=.05;
  assert.equal((await quiet.duck.begin()).ok,false);
  assert.equal(quiet.media.volume,.05);
});

test('closing restores the lease and refuses new ducking', async () => {
  const env = fixture();
  await env.duck.begin();
  assert.equal((await env.duck.close()).restored,true);
  assert.equal(env.media.volume,.8);
  assert.equal((await env.duck.begin()).ok,false);
});
