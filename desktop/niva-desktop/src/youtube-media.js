const BROWSERS = ['Google Chrome', 'Microsoft Edge', 'Brave Browser'];

function youtubeURL(value) {
  try {
    const url = new URL(value);
    return url.protocol === 'https:' && ['youtube.com', 'www.youtube.com', 'music.youtube.com', 'm.youtube.com'].includes(url.hostname)
      && !url.username && !url.password && (url.pathname === '/watch' || url.hostname === 'music.youtube.com');
  } catch { return false; }
}

function tabScript(tab, source, readAfterNavigation = false) {
  const guarded = `(() => { ${readAfterNavigation ? `const url=new URL(location.href);if(url.protocol!=='https:'||!['youtube.com','www.youtube.com','music.youtube.com','m.youtube.com'].includes(url.hostname))return JSON.stringify({ok:false,error:'target_changed'});` : `if (location.href !== ${JSON.stringify(tab.url)}) return JSON.stringify({ok:false,error:'target_changed'});`} return (${source}); })()`;
  return `tell application ${JSON.stringify(tab.browser)}
if not running then error "Browser stopped"
set targetWindow to first window whose id is ${tab.windowId}
if mode of targetWindow is not "normal" then error "Private window excluded"
set targetTab to first tab of targetWindow whose id is ${tab.tabId}
${readAfterNavigation ? '' : `if URL of targetTab is not ${JSON.stringify(tab.url)} then error "Browser target changed"`}
return execute targetTab javascript ${JSON.stringify(guarded)}
end tell`;
}

const PROBE = `(() => { const media = document.querySelector('video, audio'); return JSON.stringify({ok:true,title:String(document.title || '').slice(0,300),hasMedia:!!media,paused:media ? media.paused : true,ended:media ? media.ended : false}); })()`;
const TRACK_PROBE = `(() => { const media = document.querySelector('video, audio'); const player=document.querySelector('#movie_player');const data=player?.getVideoData?.();const id=new URL(location.href).searchParams.get('v');const volume=media?Number(media.volume):0;const muted=media?Boolean(media.muted):true;const playerMatches=data?.video_id===id;const visibleTitle=String(document.querySelector('ytd-watch-metadata h1 yt-formatted-string, h1.ytd-watch-metadata')?.textContent||'').replace(/\\s+/g,' ').trim();const documentTitle=String(document.title||'').replace(/^\\(\\d+\\)\\s*/, '').replace(/\\s*-\\s*YouTube\\s*$/i,'').trim();const mediaTitle=playerMatches?String(data?.title||'').trim():(visibleTitle||documentTitle);return JSON.stringify({ok:true,title:String(document.title || '').slice(0,300),hasMedia:!!media,paused:media ? media.paused : true,ended:media ? media.ended : false,readyState:media?.readyState,videoId:id&&media&&mediaTitle?id:null,mediaTitle:id&&media?mediaTitle:null,titleSource:playerMatches?'player':visibleTitle?'visible-heading':'document-title',url:location.href,ad:!!player?.classList?.contains('ad-showing'),currentTime:media?Number(media.currentTime)||0:0,volume,muted,audible:!!media&&!media.paused&&!media.ended&&!muted&&volume>0}); })()`;

function trackChangeScript(action) {
  return `(() => {const player=document.querySelector('#movie_player');const data=player?.getVideoData?.();const id=new URL(location.href).searchParams.get('v');
  if(!id||data?.video_id!==id||player?.classList?.contains('ad-showing'))return JSON.stringify({ok:false,message:'ยังตรวจเพลงปัจจุบันไม่ได้ค่ะ ยังไม่ได้ข้ามเพลง'});
  const button=document.querySelector(${JSON.stringify(action==='browser.media_previous'?'.ytp-prev-button':'.ytp-next-button')});
  if(!button||button.disabled||button.getAttribute('aria-disabled')==='true'||button.getClientRects().length===0)return JSON.stringify({ok:false,message:'ตัวเล่นนี้ไม่มีปุ่มเปลี่ยนเพลงที่ใช้ได้ค่ะ ยังไม่ได้เปลี่ยนเพลง'});
  button.click();return JSON.stringify({ok:true,beforeVideoId:id});})()`;
}

function tabName(tab) {
  return String(tab.state.title || '').replace(/[\r\n\x00-\x1f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 200)
    || `YouTube (${tab.browser}, แท็บ ${tab.tabId})`;
}

async function runYouTubeMedia(source, run, action, memory = null, wait = ms => new Promise(resolve=>setTimeout(resolve,ms))) {
  const candidates = [], failures = [];
  let running;
  try {
    running = String(await run('tell application "System Events" to return name of every application process whose background only is false')).split(',').map(name => name.trim());
  } catch {
    return JSON.stringify({ok:false, error:'browser_inventory_unavailable', message:'ยังอ่านรายชื่อเบราว์เซอร์จากเครื่องไม่ได้ค่ะ ตรวจสิทธิ์ Automation ของ NIVA ก่อน ยังไม่ได้เปลี่ยนการเล่นเพลง'});
  }
  for (const browser of BROWSERS.filter(name => running.includes(name))) {
    let raw;
    try {
      raw = await run(`tell application ${JSON.stringify(browser)}
if not running then return ""
set rows to ""
repeat with w in windows
if mode of w is "normal" then
repeat with t in tabs of w
set rows to rows & (id of w as text) & (ASCII character 31) & (id of t as text) & (ASCII character 31) & (URL of t) & linefeed
end repeat
end if
end repeat
return rows
end tell`);
    } catch { failures.push(browser); continue; }
    const rows = String(raw).split('\n').filter(Boolean);
    if (rows.length > 200) { failures.push(browser); continue; }
    let inspected = 0;
    for (const row of rows) {
      const [window, id, url] = row.split('\x1f');
      if (!/^\d+$/.test(window || '') || !/^\d+$/.test(id || '') || !youtubeURL(url)) continue;
      if (++inspected > 12) { failures.push(browser); break; }
      const tab = {browser, windowId: Number(window), tabId: Number(id), url};
      if (!Number.isSafeInteger(tab.windowId) || !Number.isSafeInteger(tab.tabId)) continue;
      try {
        const state = JSON.parse(await run(tabScript(tab, PROBE)));
        if (state.ok && state.hasMedia) candidates.push({...tab, state});
        else if (!state.ok) failures.push(browser);
      } catch { failures.push(browser); }
    }
  }
  const playing = candidates.filter(tab => !tab.state.paused && !tab.state.ended);
  // No effect is attempted while a possibly playing tab could not be inspected.
  if (failures.length) return JSON.stringify({ok:false, error:'media_inspection_unavailable', message:'ยังตรวจแท็บ YouTube ได้ไม่ครบค่ะ ตรวจสิทธิ์ Automation และ Allow JavaScript from Apple Events ของเบราว์เซอร์ก่อน ยังไม่ได้หยุดเพลง'});
  let choices = playing.length ? playing : candidates;
  const recent = memory?.target;
  if (!playing.length && recent && Date.now() - recent.at >= 0 && Date.now() - recent.at < 300000) {
    const remembered = candidates.find(tab => tab.browser === recent.browser && tab.windowId === recent.windowId && tab.tabId === recent.tabId && tab.url === recent.url);
    if (remembered) choices = [remembered];
  }
  if (choices.length > 1) return JSON.stringify({ok:false, error:'ambiguous_media_target', needsClarification:true, question:'ต้องการควบคุมแท็บไหนคะ', candidates:choices.map(tab => ({title:tabName(tab),browser:tab.browser})), message:'พบแท็บ YouTube หลายแท็บค่ะ:\n' + choices.map(tab => `- ${tabName(tab)} · ${tab.browser}`).join('\n') + '\nต้องการควบคุมแท็บไหน? ยังไม่ได้เปลี่ยนการเล่นเพลง'});
  if (!choices.length) return JSON.stringify({ok:false, error:'media_target_unavailable', message:'ยังไม่พบตัวเล่น YouTube ในแท็บปกติที่อ่านได้ค่ะ ไม่ได้หมายความว่าไม่มีเพลงเล่นอยู่ และยังไม่ได้เปลี่ยนการเล่นเพลง'});
  const target = choices[0];
  if(action==='browser.media_status'){
    const state=JSON.parse(await run(tabScript(target,TRACK_PROBE)));
    const title=String(state.mediaTitle||'').replace(/[\r\n\x00-\x1f]/g,' ').replace(/\s+/g,' ').trim().slice(0,300);
    if(!state.ok||!state.hasMedia||!state.videoId||!title||state.ad){
      return JSON.stringify({ok:false,error:'current_media_unverified',message:'ยังอ่านชื่อเพลงปัจจุบันจากตัวเล่น YouTube ไม่ครบค่ะ จึงไม่ใช้ชื่อเพลงเก่ามาตอบแทน'});
    }
    if(memory)memory.target={browser:target.browser,windowId:target.windowId,tabId:target.tabId,url:state.url,at:Date.now()};
    return JSON.stringify({ok:true,verified:true,action,selectedTitle:title,title,playbackVideoId:state.videoId,url:state.url,
      playing:!state.paused&&!state.ended,audible:state.audible===true,muted:state.muted===true,currentTime:state.currentTime,
      browser:target.browser,message:`เพลงที่ตัวเล่นเปิดอยู่ตอนนี้คือ ${title}`});
  }
  if(action==='browser.media_skip_ad'){
    const before=JSON.parse(await run(tabScript(target,TRACK_PROBE)));
    if(!before.ok||!before.ad)return JSON.stringify({ok:false,message:'ตอนนี้ไม่พบโฆษณาที่ข้ามได้ในแท็บนี้ค่ะ'});
    const clicked=JSON.parse(await run(tabScript(target,`(() => {
      const player=document.querySelector('#movie_player');
      if(!player?.classList.contains('ad-showing'))return JSON.stringify({ok:false});
      const button=[...player.querySelectorAll('.ytp-skip-ad-button,.ytp-ad-skip-button,.ytp-ad-skip-button-modern')].find(b=>!b.disabled&&b.getAttribute('aria-disabled')!=='true'&&b.getClientRects().length>0);
      if(!button)return JSON.stringify({ok:false});
      button.click();return JSON.stringify({ok:true});})()`)));
    if(!clicked.ok)return JSON.stringify({ok:false,message:'ปุ่มข้ามโฆษณายังไม่พร้อมค่ะ โฆษณาบางรายการข้ามไม่ได้'});
    for(let attempt=0;attempt<12;attempt++){
      await wait(250);
      const state=JSON.parse(await run(tabScript(target,TRACK_PROBE)));
      if(state.ok&&state.hasMedia&&!state.ad)return JSON.stringify({ok:true,message:'ข้ามโฆษณาแล้วค่ะ'});
    }
    return JSON.stringify({ok:false,message:'กดปุ่มข้ามแล้ว แต่ยังตรวจพบโฆษณาอยู่ค่ะ'});
  }
  if(action==='browser.media_next'||action==='browser.media_previous'){
    const change=JSON.parse(await run(tabScript(target,trackChangeScript(action))));
    if(!change.ok||!change.beforeVideoId)return JSON.stringify({...change,ok:false});
    for(let attempt=0;attempt<20;attempt++){
      await wait(250);
      const state=JSON.parse(await run(tabScript(target,TRACK_PROBE,true)));
      if(!state.ok||!youtubeURL(state.url))return JSON.stringify({ok:false,message:'แท็บเปลี่ยนไปนอกตัวเล่นค่ะ ยังยืนยันผลไม่ได้'});
      if(state.videoId&&state.videoId!==change.beforeVideoId&&state.mediaTitle&&!state.ad&&state.hasMedia&&!state.paused&&!state.ended&&state.readyState>=2){
        const title=String(state.mediaTitle).replace(/[\r\n\x00-\x1f]/g,' ').slice(0,300);
        if(memory)memory.target={browser:target.browser,windowId:target.windowId,tabId:target.tabId,url:state.url,at:Date.now()};
        return JSON.stringify({ok:true,verified:true,playbackStarted:true,selectedTitle:title,playbackVideoId:state.videoId,title,browser:target.browser,message:`เปลี่ยนเพลงแล้วค่ะ กำลังเล่น ${title}`});
      }
    }
    return JSON.stringify({ok:false,message:'ส่งคำสั่งเปลี่ยนเพลงแล้ว แต่ยังยืนยันว่าเพลงใหม่เริ่มเล่นไม่ได้ค่ะ'});
  }
  const result = JSON.parse(await run(tabScript(target, source)));
  if (result.ok && action === 'browser.media_pause') {
    const state = JSON.parse(await run(tabScript(target, PROBE)));
    if (!state.ok || !state.hasMedia || !state.paused) return JSON.stringify({ok:false, message:`ส่งคำสั่งหยุดเพลงในแท็บ “${tabName(target)}” แล้ว แต่ยังยืนยันว่าหยุดไม่ได้ค่ะ`});
    result.verified = true;
  }
  const title = tabName(target);
  if (result.ok) {
    if (memory) memory.target = {browser:target.browser,windowId:target.windowId,tabId:target.tabId,url:target.url,at:Date.now()};
    result.message = action === 'browser.media_pause' ? `หยุดเพลงในแท็บ “${title}” แล้วค่ะ`
      : `${result.message || 'ส่งคำสั่งควบคุมสื่อแล้ว'} · แท็บ “${title}”`;
  } else {
    result.message = `${result.message || 'ยังควบคุมสื่อไม่สำเร็จค่ะ'} · แท็บ “${title}”`;
  }
  return JSON.stringify({...result, title, browser: target.browser});
}

module.exports = {runYouTubeMedia, youtubeURL, tabScript, trackChangeScript};
