const test = require("node:test");
const assert = require("node:assert/strict");
const vm = require("node:vm");

test('view counts support Thai and English metadata without guessing missing counts',()=>{
 const {parseYouTubeViews}=require('./youtube-autoplay');
 for(const [label,expected] of [['1,234,567 views',1234567],['1.2M views',1200000],['การดู 3.4 ล้าน ครั้ง',3400000],['การดู 2.5 หมื่น ครั้ง',25000],['900K views',900000],['3.1B views',3100000000]])assert.equal(parseYouTubeViews(label),expected,label);
 for(const label of ['1989 Official MV','3 years ago','No views available',''])assert.equal(parseYouTubeViews(label),null);
});

test('search selects highest observed views after song and original-version filtering',()=>{
 const item=(title,id,metadata,modern=false)=>{
  const heading={textContent:title,href:'https://www.youtube.com/watch?v='+id};
  return {querySelector:selector=>{
   if(selector==='#video-title')return modern?null:heading;
   if(selector==='a#video-title, a#thumbnail')return modern?null:heading;
   if(selector==='a.yt-lockup-metadata-view-model__title')return modern?heading:null;
   if(selector==='#metadata-line')return modern?null:{textContent:metadata};
   if(selector==='yt-content-metadata-view-model')return {textContent:metadata};
   return null;
  }};
 };
 const location={href:'https://www.youtube.com/results?search_query=Lost+Stars'};
 const candidates=[item('Lost Stars Official MV','low123DEF45','100K views'),
  item('Unrelated Song','bad123DEF45','9B views'),
  item('Lost Stars Cover','cov123DEF45','5B views'),
  item('Adam Levine Lost Stars','top123DEF45','การดู 2 ล้าน ครั้ง',true)];
 const result=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript({query:'Lost Stars'}),{URL,location,document:{querySelectorAll:()=>candidates}}));
 assert.equal(result.ok,true);
 assert.equal(result.selectedViews,2000000);
 assert.equal(result.comparedCandidates,2);
 assert.match(location.href,/v=top123DEF45/);
 assert.equal(result.selection,'highest_observed_views_among_relevant_results');
});

test('unknown view count is not reported as most viewed and external targets cannot navigate',()=>{
 for(const url of ['https://www.youtube.com/watch?v=abc123DEF45','https://evil.test/watch?v=abc123DEF45']){
  const heading={textContent:'Lost Stars',href:url};
  const location={href:'https://www.youtube.com/results?search_query=Lost+Stars'};
  const item={querySelector:selector=>selector==='#metadata-line'?{textContent:'2 years ago'}:heading};
  const result=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript({query:'Lost Stars'}),{URL,location,document:{querySelectorAll:()=>[item]}}));
  if(url.includes('evil.test')){assert.equal(result.ok,false);assert.match(location.href,/results/);}
  else{assert.equal(result.selectedViews,null);assert.equal(result.selection,'relevance_without_view_count');}
 }
});

test('search waits for view metadata before falling back to relevance',()=>{
 const heading={textContent:'Lost Stars',href:'https://www.youtube.com/watch?v=abc123DEF45'};
 const item={querySelector:selector=>selector==='#metadata-line'?{textContent:''}:heading};
 const location={href:'https://www.youtube.com/results?search_query=Lost+Stars'};
 const document={querySelectorAll:()=>[item]};
 const pending=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript({query:'Lost Stars',requireViewCounts:true}),{URL,location,document}));
 assert.equal(pending.stage,'view-count-loading');
 assert.match(location.href,/results/);
 const fallback=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript({query:'Lost Stars',requireViewCounts:true,allowUnknownViews:true}),{URL,location,document}));
 assert.equal(fallback.ok,true);assert.equal(fallback.selectedViews,null);
});

test('a different video cannot be played as the highest-view selection',()=>{
 let plays=0;
 const result=JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({expectedVideoId:'top123DEF45'}),{
  location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},document:{querySelector:selector=>selector==='video'?{play(){plays++;}}:null}}));
 assert.equal(result.ok,false);assert.equal(result.stage,'selected-video-changed');assert.equal(plays,0);
});

test('fun genre searches play a matching search candidate without requiring genre words in the song title',async()=>{
 const location={href:'https://www.youtube.com/results?search_query=upbeat+music'};
 const title='Happy Dance Official MV',videoId='top123DEF45';
 const heading={textContent:title,href:'https://www.youtube.com/watch?v='+videoId};
 const item={querySelector:selector=>selector==='#metadata-line'?{textContent:'20M views'}:heading};
 const media={paused:false,ended:false,readyState:4,currentTime:0,volume:1};
 const document={querySelectorAll:()=>[item],querySelector:selector=>selector==='video'?media:
  {getVideoData:()=>({video_id:videoId,title})}};
 const result=await startYouTubePlayback({input:{query:'แนวสนุก',genericMusicRequest:true,musicCategoryRequest:true},
  searchResults:true,wait:async()=>{media.currentTime+=.5;},
  execute:async script=>vm.runInNewContext(script,{URL,location,document})});
 assert.equal(result.ok,true);
 assert.equal(result.selectedTitle,title);
 assert.equal(result.selectedViews,20000000);
 assert.match(location.href,/\/watch\?/);
});

const {
  buildSelectFirstResultScript,
  parseResult,
  startYouTubePlayback,
  PLAY_CURRENT_VIDEO_SCRIPT,
  buildPlayCurrentVideoScript,
  musicTitleMatches,
} = require("./youtube-autoplay");

test("an already playing video is never toggled or played again", () => {
  let calls = 0;
  const media = { paused: false, ended: false, muted: true, readyState: 4, currentTime: 12,
    play: () => { calls++; return Promise.resolve(); } };
  const execute = () => JSON.parse(vm.runInNewContext(PLAY_CURRENT_VIDEO_SCRIPT, {
    location: { href: "https://www.youtube.com/watch?v=test" },
    document: { querySelector: (selector) => {
      return selector === 'video' ? media : {getVideoData:()=>({video_id:'test',title:'Adam Levine - Lost Stars'})};
    } },
  }));
  assert.equal(execute().ok, true);
  assert.equal(execute().ok, true);
  assert.equal(calls, 0);
  assert.equal(media.muted, false);
});

test("paused video receives only an explicit play and waits for actual playback", () => {
  let calls = 0;
  const media = { paused: true, ended: false, readyState: 1, play: () => { calls++; return Promise.resolve(); } };
  const result = JSON.parse(vm.runInNewContext(PLAY_CURRENT_VIDEO_SCRIPT, {
    location: { href: "https://www.youtube.com/watch?v=test" },
    document: { querySelector: selector => selector === 'video' ? media : {getVideoData:()=>({video_id:'test',title:'Lost Stars'})} },
  }));
  assert.equal(calls, 1);
  assert.equal(result.ok, false);
  assert.equal(result.stage, "playback-blocked");
});

test("blocked autoplay never sends a global toggle fallback or claims success", async () => {
  let toggles = 0;
  const result = await startYouTubePlayback({ execute: async () => ({ ok: false, stage: "playback-blocked" }),
    input: {}, searchResults: false, fallback: async () => { toggles++; }, wait: async () => {} });
  assert.equal(result.ok, false);
  assert.equal(toggles, 0);
});

test("selection script navigates to a clean autoplay watch URL", () => {
  const script = buildSelectFirstResultScript({ query: "ชื่นใจ", randomizeTop: false });
  assert.match(script, /ytd-video-renderer/);
  assert.match(script, /searchParams\.set\('autoplay', '1'\)/);
  assert.match(script, /ชื่นใจ/);
});

test("parseResult treats malformed browser output as a failed attempt", () => {
  assert.deepEqual(parseResult("not-json"), { ok: false });
});

test("autoplay retries search loading and verifies actual playback", async () => {
  const outputs = [
    { ok: false, stage: "search-loading" },
    { ok: true, stage: "navigating", title: "ชื่นใจ" },
    { ok: false, stage: "player-loading" },
    { ok: true, stage: "playing", selectedTitle:'ชื่นใจ จากตัวเล่น',videoId:'abc123DEF45',currentTime:0 },
    { ok: true, stage: "playing", selectedTitle:'ชื่นใจ จากตัวเล่น',videoId:'abc123DEF45',currentTime:0.5 },
  ];
  let calls = 0;
  const result = await startYouTubePlayback({
    execute: async () => JSON.stringify(outputs[calls++]),
    input: { query: "ชื่นใจ" },
    searchResults: true,
    wait: async () => {},
  });

  assert.equal(result.ok, true);
  assert.equal(result.selectedTitle, "ชื่นใจ จากตัวเล่น");
  assert.equal(calls, 5);
});

test("autoplay reports failure instead of claiming a search page is playing", async () => {
  const result = await startYouTubePlayback({
    execute: async () => JSON.stringify({ ok: false, stage: "search-loading" }),
    input: { query: "ชื่นใจ" },
    searchResults: true,
    wait: async () => {},
  });

  assert.equal(result.ok, false);
  assert.equal(result.stage, "search-timeout");
});

test('title matching excludes unrelated rank-one and partial English words',()=>{
 assert.equal(musicTitleMatches('Lost Stars','Adam Levine - Lost Stars'),true);
 assert.equal(musicTitleMatches('Lost Stars','ไหนว่าเด็กใต้ไม่ใช่สเปค'),false);
 assert.equal(musicTitleMatches('Lost Stars','Lost Starship'),false);
});

test('player title and video ID must be observable before playback succeeds',()=>{
 const media={paused:false,ended:false,readyState:4};
 const run=(data,ad=false)=>JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({query:'Lost Stars'}),{
  location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
  document:{querySelector:selector=>selector==='video'?media:{getVideoData:()=>data,classList:{contains:()=>ad}}},
 }));
 assert.equal(run({video_id:'abc123DEF45',title:'Adam Levine - Lost Stars'}).ok,true);
 assert.equal(run({video_id:'other',title:'Lost Stars'}).ok,false);
 assert.equal(run({video_id:'abc123DEF45',title:''}).ok,false);
 assert.equal(run({video_id:'abc123DEF45',title:'Wrong Song'}).stage,'title-mismatch');
 assert.equal(run({video_id:'abc123DEF45',title:'Lost Stars'},true).stage,'advertisement');
});

test('search-only title never becomes verified playback title',async()=>{
 const result=await startYouTubePlayback({execute:async()=>({ok:true,stage:'playing'}),input:{query:'Lost Stars',title:'Search result title'},searchResults:false,wait:async()=>{}});
 assert.equal(result.ok,false);
});

test('search result fallback cannot navigate to an unrelated official video',()=>{
 const makeItem=title=>({textContent:title,querySelector:selector=>selector==='#video-title'?{textContent:title}: {href:'https://www.youtube.com/watch?v=abc123DEF45',textContent:title}});
 for(const titles of [['ไหนว่าเด็กใต้ไม่ใช่สเปค Official MV'],['ไหนว่าเด็กใต้ไม่ใช่สเปค Official MV','Adam Levine - Lost Stars']]){
  const location={href:'https://www.youtube.com/results?search_query=Lost+Stars'};
  const output=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript({query:'Lost Stars'}),{URL,location,document:{querySelectorAll:()=>titles.map(makeItem)}}));
  if(titles.length===1){assert.equal(output.ok,false);assert.match(location.href,/results/);}
  else{assert.equal(output.ok,true);assert.match(output.title,/Lost Stars/);}
 }
});

test('generic music does not require the generic search phrase in the observed title', async () => {
 const media={paused:false,ended:false,readyState:4};
 const result=JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({query:'เพลงฮิต',genericMusicRequest:true}),{
  location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
  document:{querySelector:selector=>selector==='video'?media:{getVideoData:()=>({video_id:'abc123DEF45',title:'Adam Levine - Lost Stars'})}},
 }));
 assert.equal(result.ok,true);
 assert.equal(result.selectedTitle,'Adam Levine - Lost Stars');
});

test('random hits fallback leaves search, starts the video, and returns the actual song title',async()=>{
 const input={query:'เพลงฮิตไทย official music video',genericMusicRequest:true,randomizeTop:true};
 const title='Katy Perry - Roar (Official)',videoId='abc123DEF45';
 const location={href:'https://www.youtube.com/results?search_query=popular+music'};
 const link={href:`https://www.youtube.com/watch?v=${videoId}`,textContent:title};
 const item={textContent:title,querySelector:selector=>selector==='#video-title'?{textContent:title}:link};
 let plays=0;
 const media={paused:true,ended:false,readyState:4,currentTime:0,play(){plays++;this.paused=false;return Promise.resolve();}};
 const document={querySelectorAll:()=>[item],querySelector:selector=>selector==='video'?media:{getVideoData:()=>({video_id:videoId,title})}};
 const result=await startYouTubePlayback({input,searchResults:true,wait:async()=>{if(!media.paused)media.currentTime+=0.5;},
   execute:async script=>vm.runInNewContext(script,{URL,location,document})});
 assert.equal(result.ok,true);assert.equal(result.stage,'playing');assert.equal(plays,1);
 assert.match(location.href,/\/watch\?v=abc123DEF45/);
 assert.equal(result.selectedTitle,title);assert.equal(result.videoId,videoId);
});

test('missing player metadata falls back to matching response or structured DOM metadata',()=>{
 for(const fallback of ['response','watch','micro']){
  const media={paused:false,ended:false,readyState:4,currentTime:2,volume:1};
  const details={videoId:'abc123DEF45',title:'Adam Levine - Lost Stars'};
  const player={getVideoData:()=>({}),getPlayerResponse:()=>fallback==='response'?{videoDetails:details}:undefined};
  const micro={querySelector:selector=>({getAttribute:()=>selector.includes('videoId')?details.videoId:details.title})};
  const result=JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({query:'Lost Stars'}),{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{querySelector:selector=>selector==='video'?media:selector==='#movie_player'?player:
    selector==='ytd-watch-flexy'?(fallback==='watch'?{playerData:{videoDetails:details}}:null):fallback==='micro'?micro:null},
  }));
  assert.equal(result.ok,true,fallback);
  assert.equal(result.selectedTitle,details.title);
 }
});

test('metadata may wait for explicit play, but a stale player is never played',()=>{
 for(const stale of [false,true]){
  let plays=0;
  const media={paused:true,ended:false,readyState:4,play(){plays++;return Promise.resolve();}};
  const result=JSON.parse(vm.runInNewContext(PLAY_CURRENT_VIDEO_SCRIPT,{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{querySelector:selector=>selector==='video'?media:selector==='#movie_player'?{getVideoData:()=>stale?{video_id:'old',title:'Old Song'}:{}}:null},
  }));
  assert.equal(result.ok,false);
  assert.equal(result.stage,'metadata-loading');
  assert.equal(plays,stale?0:1);
 }
});

test('modern watch metadata pairs the visible heading with its own video ID',async()=>{
 const title='#มาใหม่แบบเฟี้ยวๆ เคียวซีน่า',videoId='qTelJ_naEOM';
 const media={paused:false,ended:false,readyState:4,currentTime:2,volume:1};
 const watch={isConnected:true,getAttribute:()=>videoId,hasAttribute:()=>false,
  querySelector:()=>({textContent:title})};
 const document={querySelector:selector=>selector==='video'?media:selector==='ytd-watch-flexy'?watch:null};
 const result=await startYouTubePlayback({input:{query:'เฟี้ยว'},searchResults:false,
  wait:async()=>{media.currentTime+=.5;},
  execute:async script=>vm.runInNewContext(script,{location:{href:`https://www.youtube.com/watch?v=${videoId}`},document})});
 assert.equal(result.ok,true);assert.equal(result.videoId,videoId);assert.equal(result.selectedTitle,title);
});

test('scoped DOM metadata cannot use a hidden, detached or stale watch container',()=>{
 for(const state of ['hidden','detached','stale']){
  let plays=0;
  const media={paused:true,ended:false,readyState:4,currentTime:2,volume:1,play(){plays++;return Promise.resolve();}};
  const watch={isConnected:state!=='detached',getAttribute:()=>state==='stale'?'old':'abc123DEF45',
   hasAttribute:()=>state==='hidden',querySelector:()=>({textContent:'Lost Stars'})};
  const output=JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({query:'Lost Stars'}),{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{querySelector:selector=>selector==='video'?media:selector==='ytd-watch-flexy'?watch:null}}));
  assert.equal(output.ok,false,state);assert.equal(output.stage,'metadata-loading');
  if(state==='stale')assert.equal(plays,0);
 }
});

test('schema URL and name must belong to the same VideoObject and current video',()=>{
 for(const videoId of ['abc123DEF45','old']){
  const media={paused:false,ended:false,readyState:4,currentTime:2,volume:1};
  const micro={querySelector:selector=>({getAttribute:()=>selector.includes('"url"')?`https://www.youtube.com/watch?v=${videoId}`:selector.includes('"name"')?'Lost Stars':null})};
  const output=JSON.parse(vm.runInNewContext(buildPlayCurrentVideoScript({query:'Lost Stars'}),{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{querySelector:selector=>selector==='video'?media:selector.startsWith('[itemtype=')?micro:null}}));
  assert.equal(output.ok,videoId==='abc123DEF45');
 }
});

test('fallback metadata cannot override stale player identity or use the browser title',()=>{
 for(const stale of [false,true]){
  const media={paused:false,ended:false,readyState:4};
  const result=JSON.parse(vm.runInNewContext(PLAY_CURRENT_VIDEO_SCRIPT,{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{title:'Lost Stars - YouTube',querySelector:selector=>selector==='video'?media:selector==='#movie_player'?{
    getVideoData:()=>({video_id:stale?'old':undefined}),getPlayerResponse:()=>stale?{videoDetails:{videoId:'abc123DEF45',title:'Lost Stars'}}:undefined,
   }:null},
  }));
  assert.equal(result.ok,false);
 }
});

test('zero player volume and seeking are not verified playback',()=>{
 for(const state of [{volume:0},{volume:1,seeking:true}]){
  const media={paused:false,ended:false,readyState:4,...state};
  const result=JSON.parse(vm.runInNewContext(PLAY_CURRENT_VIDEO_SCRIPT,{
   location:{href:'https://www.youtube.com/watch?v=abc123DEF45'},
   document:{querySelector:selector=>selector==='video'?media:selector==='#movie_player'?{getVideoData:()=>({video_id:'abc123DEF45',title:'Lost Stars'})}:null},
  }));
  assert.equal(result.ok,false);
 }
});

test('frozen playback or missing progress never reports success',async()=>{
 for(const currentTime of [5,undefined]){
  const result=await startYouTubePlayback({input:{},searchResults:false,wait:async()=>{},
   execute:async()=>({ok:true,stage:'playing',selectedTitle:'Lost Stars',videoId:'abc123DEF45',currentTime})});
  assert.equal(result.ok,false);
  assert.equal(result.stage,'playback-stalled');
 }
});

test('progress must belong to the same song, without intervening ads or loading',async()=>{
 const observations=[
  {ok:true,stage:'playing',videoId:'old',selectedTitle:'Old Song',currentTime:3},
  {ok:true,stage:'playing',videoId:'new',selectedTitle:'New Song',currentTime:5},
  {ok:false,stage:'advertisement'},
  {ok:true,stage:'playing',videoId:'new',selectedTitle:'New Song',currentTime:6},
  {ok:true,stage:'playing',videoId:'new',selectedTitle:'New Song',currentTime:6.5},
 ];
 let calls=0;
 const result=await startYouTubePlayback({input:{},searchResults:false,wait:async()=>{},execute:async()=>observations[calls++]});
 assert.equal(result.ok,true);
 assert.equal(result.selectedTitle,'New Song');
 assert.equal(calls,5);
});

test('Chrome permission failure stops immediately instead of timing out',async()=>{
 let calls=0;
 const result=await startYouTubePlayback({execute:async()=>{calls++;throw new Error('JavaScript from Apple Events is disabled (-2700)');},input:{},searchResults:true,wait:async()=>assert.fail('must not wait')});
 assert.equal(calls,1);
 assert.equal(result.stage,'permission-required');
 assert.match(result.message,/Allow JavaScript from Apple Events/);
});

test('closed music tab never turns into a playback timeout',async()=>{
 const result=await startYouTubePlayback({execute:async()=>'__NIVA_NO_YOUTUBE_TAB__',input:{},searchResults:false,wait:async()=>assert.fail('must not wait')});
 assert.equal(result.stage,'tab-unavailable');
});

test('playback failure retains its last observed cause without claiming success',async()=>{
 for(const stage of ['advertisement','metadata-loading','playback-blocked','player-loading','navigation-loading']){
  const result=await startYouTubePlayback({execute:async()=>({ok:false,stage}),input:{},searchResults:false,wait:async()=>{}});
  assert.equal(result.ok,false);
  assert.equal(result.stage,stage);
  assert.ok(result.message.length>20);
 }
});

test('artist requests select a matching artist title, not unrelated rank one',async()=>{
 const location={href:'https://www.youtube.com/results?search_query=Katy+Perry'};
 const item=title=>({textContent:title,querySelector:selector=>selector==='#video-title'?{textContent:title}:{href:'https://www.youtube.com/watch?v=abc123DEF45',textContent:title}});
 const input={query:'Katy Perry',musicRequestKind:'artist'};
 const selected=JSON.parse(vm.runInNewContext(buildSelectFirstResultScript(input),{URL,location,document:{querySelectorAll:()=>['Unrelated Official Video','Katy Perry - Roar (Official)'].map(item)}}));
 assert.equal(selected.ok,true);
 assert.match(selected.title,/Katy Perry/);
 const failed=await startYouTubePlayback({execute:async()=>({ok:false,stage:'no-title-match'}),input,searchResults:true,wait:async()=>{}});
 assert.equal(failed.ok,false);
 assert.match(failed.message,/เพลงของ Katy Perry/);
 assert.match(failed.message,/ระบุชื่อเพลง/);
 assert.doesNotMatch(failed.message,/บอกชื่อศิลปิน/);
});
