const test = require('node:test');
const assert = require('node:assert/strict');
const {runYouTubeMedia, youtubeURL} = require('./youtube-media');

test('media status returns the live player title instead of remembered song context', async () => {
  const calls=[];
  const run=async script=>{
    calls.push(script);
    if(script.includes('System Events'))return 'Google Chrome';
    if(script.includes('repeat with w in windows'))return '1\x1f2\x1fhttps://www.youtube.com/watch?v=Q5SEFSLTYMc\n';
    if(script.includes('mediaTitle'))return JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false,readyState:4,
      videoId:'Q5SEFSLTYMc',mediaTitle:'จำบ่เป็น - ธีร์ ทีเร็กซ์ [OFFICIAL MV]',url:'https://www.youtube.com/watch?v=Q5SEFSLTYMc',ad:false,currentTime:42,volume:1,muted:false,audible:true});
    return JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false,title:'จำบ่เป็น - YouTube'});
  };
  const result=JSON.parse(await runYouTubeMedia('JSON.stringify({ok:false})',run,'browser.media_status',{}));
  assert.equal(result.ok,true);
  assert.equal(result.selectedTitle,'จำบ่เป็น - ธีร์ ทีเร็กซ์ [OFFICIAL MV]');
  assert.equal(result.playing,true);
  assert.equal(result.audible,true);
});
const SOURCE = "(() => { document.querySelector('video').pause(); return JSON.stringify({ok:true}); })()";

for (const skippable of [true, false]) test(`ad skip verifies playback transition, skippable=${skippable}`, async () => {
  let clicks = 0;
  const run = async script => {
    if(script.includes('System Events')) return 'Google Chrome';
    if(script.includes('set rows')) return '1\x1f2\x1fhttps://www.youtube.com/watch?v=abc';
    if(script.includes('button.click()')) { if(skippable) clicks++; return JSON.stringify({ok:skippable}); }
    return JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false,ad:clicks===0});
  };
  const result=JSON.parse(await runYouTubeMedia('',run,'browser.media_skip_ad',null,async()=>{}));
  assert.equal(result.ok,skippable);
  assert.equal(clicks,skippable?1:0);
});

function fake({rows = '1\x1f2\x1fhttps://www.youtube.com/watch?v=abc', deny = false, playing = true, moved = false} = {}) {
  const effects = [];
  let paused = !playing;
  const run = async script => {
    if (script.includes('System Events')) return 'Google Chrome, Code';
    assert.ok(script.includes('tell application "Google Chrome"'));
    if (script.includes('set rows')) {
      assert.ok(script.includes('mode of w is "normal"'));
      return rows;
    }
    assert.ok(script.includes('if mode of targetWindow is not "normal"'));
    assert.ok(script.includes('if URL of targetTab is not'));
    assert.ok(script.includes('location.href !=='));
    if (deny) throw Error('JavaScript from Apple Events disabled');
    if (script.includes('hasMedia')) return JSON.stringify({ok:true,title:'Adam Levine - Lost Stars - YouTube',hasMedia:true,paused,ended:false});
    if (moved) throw Error('Browser target changed');
    effects.push(script);
    paused = true;
    return JSON.stringify({ok:true});
  };
  return {run, effects};
}

test('pauses a manually opened YouTube tab without a managed session and verifies it', async () => {
  const env = fake();
  const result = JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause'));
  assert.equal(result.ok, true);
  assert.equal(result.verified, true);
  assert.ok(result.message.includes('Adam Levine - Lost Stars'));
  assert.equal(result.title, 'Adam Levine - Lost Stars - YouTube');
  assert.equal(env.effects.length, 1);
  assert.equal(env.effects[0].includes('\nactivate\n'), false);
});

test('multiple playing tabs require a choice without changing any of them', async () => {
  const env = fake({rows: '1\x1f2\x1fhttps://www.youtube.com/watch?v=a\n1\x1f3\x1fhttps://www.youtube.com/watch?v=b'});
  const result = JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause'));
  assert.equal(result.error, 'ambiguous_media_target');
  assert.ok(result.message.includes('Adam Levine - Lost Stars'));
  assert.equal(result.candidates.length, 2);
  assert.equal(env.effects.length, 0);
});

test('permission failure is not reported as no music playing', async () => {
  const env = fake({deny: true});
  const result = JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause'));
  assert.equal(result.error, 'media_inspection_unavailable');
  assert.equal(env.effects.length, 0);
});

test('navigation after inspection aborts the effect', async () => {
  const env = fake({moved: true});
  await assert.rejects(runYouTubeMedia(SOURCE, env.run, 'browser.media_pause'), /target changed/);
  assert.equal(env.effects.length, 0);
});

test('an already paused single tab is handled idempotently', async () => {
  const env = fake({playing: false});
  assert.equal(JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause')).verified, true);
});

test('missing readable player does not claim music is absent', async () => {
  const env = fake({rows: ''});
  const result = JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause'));
  assert.equal(result.error, 'media_target_unavailable');
  assert.equal(env.effects.length, 0);
});

test('only actual YouTube HTTPS player URLs are eligible', () => {
  assert.equal(youtubeURL('https://www.youtube.com/watch?v=abc&list=123'), true);
  for (const url of ['https://youtube.com.evil.test/watch', 'https://www.youtube.com/results?q=x', 'https://user:password@youtube.com/watch', 'javascript:alert(1)']) assert.equal(youtubeURL(url), false);
});

test('next track clicks once and reports only an observed changed playing video',async()=>{
 for(const changed of [true,false]){
  let clicks=0;
  const run=async script=>{
   if(script.includes('System Events'))return 'Google Chrome';
   if(script.includes('set rows'))return '1\x1f2\x1fhttps://www.youtube.com/watch?v=old';
   if(script.includes('hasMedia')){
    const id=clicks&&changed?'new':'old';
    return JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false,readyState:4,videoId:id,mediaTitle:id==='new'?'New Song':'Old Song',title:'YouTube',url:`https://www.youtube.com/watch?v=${id}`});
   }
   assert.ok(script.includes('button.click()'));assert.ok(script.includes('if URL of targetTab is not'));
   clicks++;return JSON.stringify({ok:true,beforeVideoId:'old'});
  };
  const result=JSON.parse(await runYouTubeMedia('',run,'browser.media_next',{},async()=>{}));
  assert.equal(clicks,1);assert.equal(result.ok,changed);
  if(changed){assert.equal(result.selectedTitle,'New Song');assert.equal(result.playbackVideoId,'new');assert.equal(result.verified,true);}
  else assert.notEqual(result.verified,true);
 }
});

test('missing skip button causes no effect',()=>{
 const vm=require('node:vm'),{trackChangeScript}=require('./youtube-media');
 let clicks=0;
 const output=JSON.parse(vm.runInNewContext(trackChangeScript('browser.media_previous'),{URL,location:{href:'https://youtube.com/watch?v=old'},document:{querySelector:selector=>selector==='#movie_player'?{getVideoData:()=>({video_id:'old'})}:null}}));
 assert.equal(output.ok,false);assert.equal(clicks,0);
});

test('stale, paused, ad or non-YouTube readback cannot verify a track change',async()=>{
 for(const patch of [{paused:true},{ad:true},{videoId:null},{readyState:1},{url:'https://example.com/watch?v=new'}]){
  let clicks=0;
  const run=async script=>{
   if(script.includes('System Events'))return 'Google Chrome';
   if(script.includes('set rows'))return '1\x1f2\x1fhttps://www.youtube.com/watch?v=old';
   assert.ok(script.includes('whose id is 2'));assert.ok(script.includes('Private window excluded'));
   if(script.includes('hasMedia'))return JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false,readyState:4,videoId:clicks?'new':'old',mediaTitle:'Song',url:'https://www.youtube.com/watch?v=new',...(clicks?patch:{})});
   clicks++;return JSON.stringify({ok:true,beforeVideoId:'old'});
  };
  const result=JSON.parse(await runYouTubeMedia('',run,'browser.media_previous',null,async()=>{}));
  assert.equal(result.ok,false);assert.equal(clicks,1);
 }
});

test('ambiguous playing tabs cannot be skipped',async()=>{
 const env=fake({rows:'1\x1f2\x1fhttps://www.youtube.com/watch?v=a\n1\x1f3\x1fhttps://www.youtube.com/watch?v=b'});
 const result=JSON.parse(await runYouTubeMedia('',env.run,'browser.media_next',null,async()=>{}));
 assert.equal(result.error,'ambiguous_media_target');assert.equal(env.effects.length,0);
});

test('next and previous scripts choose only their visible targeted control',()=>{
 const vm=require('node:vm'),{trackChangeScript}=require('./youtube-media');
 for(const action of ['browser.media_next','browser.media_previous']){
  let clicks=0;
  const output=JSON.parse(vm.runInNewContext(trackChangeScript(action),{URL,location:{href:'https://youtube.com/watch?v=old'},document:{querySelector:selector=>{
   if(selector==='#movie_player')return {getVideoData:()=>({video_id:'old'})};
   assert.equal(selector,action==='browser.media_next'?'.ytp-next-button':'.ytp-prev-button');
   return {getAttribute:()=>null,getClientRects:()=>[{}],click:()=>{clicks++;}};
  }}}));
  assert.equal(clicks,1);assert.equal(output.beforeVideoId,'old');
 }
});

test('finds a manually opened player in Edge without trying to start Chrome', async () => {
  const env = fake();
  const run = script => {
    if (script.includes('System Events')) return Promise.resolve('Microsoft Edge');
    assert.ok(script.includes('tell application "Microsoft Edge"'));
    return env.run(script.replaceAll('"Microsoft Edge"', '"Google Chrome"'));
  };
  const result = JSON.parse(await runYouTubeMedia(SOURCE, run, 'browser.media_pause'));
  assert.equal(result.browser, 'Microsoft Edge');
  assert.equal(result.verified, true);
});

test('pause is not successful when readback still shows playing', async () => {
  const env = fake();
  const run = script => script.includes('hasMedia')
    ? Promise.resolve(JSON.stringify({ok:true,hasMedia:true,paused:false,ended:false})) : env.run(script);
  const result = JSON.parse(await runYouTubeMedia(SOURCE, run, 'browser.media_pause'));
  assert.equal(result.ok, false);
  assert.notEqual(result.verified, true);
});

test('short follow-up remembers a paused tab only within its supplied conversation memory', async () => {
  const memory = {};
  const first = fake();
  await runYouTubeMedia(SOURCE, first.run, 'browser.media_pause', memory);
  const rows = '1\x1f2\x1fhttps://www.youtube.com/watch?v=abc\n1\x1f3\x1fhttps://www.youtube.com/watch?v=other';
  const followup = fake({rows, playing:false});
  assert.equal(JSON.parse(await runYouTubeMedia(SOURCE, followup.run, 'browser.media_pause', memory)).ok, true);
  assert.ok(followup.effects[0].includes('whose id is 2'));
  const otherChat = fake({rows, playing:false});
  assert.equal(JSON.parse(await runYouTubeMedia(SOURCE, otherChat.run, 'browser.media_pause', {})).error, 'ambiguous_media_target');
  assert.equal(otherChat.effects.length, 0);
});

test('expired or navigated memory cannot resolve multiple paused tabs', async () => {
  const base = {browser:'Google Chrome',windowId:1,tabId:2,url:'https://www.youtube.com/watch?v=abc',at:Date.now()};
  for (const target of [{...base,at:Date.now()-300001}, {...base,url:'https://www.youtube.com/watch?v=old'}]) {
    const env = fake({rows:'1\x1f2\x1fhttps://www.youtube.com/watch?v=abc\n1\x1f3\x1fhttps://www.youtube.com/watch?v=other', playing:false});
    const result = JSON.parse(await runYouTubeMedia(SOURCE, env.run, 'browser.media_pause', {target}));
    assert.equal(result.error, 'ambiguous_media_target');
    assert.equal(env.effects.length, 0);
  }
});
