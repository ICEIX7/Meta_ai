function delay(ms) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

function parseResult(raw) {
  if (raw && typeof raw === "object") return raw;
  try {
    return JSON.parse(String(raw || ""));
  } catch {
    return { ok: false };
  }
}

function musicTitleMatches(query, title) {
  const terms = String(query || '').toLowerCase()
    .replace(/\bofficial\s+(?:music\s+)?(?:video|mv)\b/gi, ' ')
    .match(/[a-z0-9]+|[\u0E00-\u0E7F]+/g) || [];
  const tokens = String(title || '').toLowerCase().match(/[a-z0-9]+|[\u0E00-\u0E7F]+/g) || [];
  return terms.length > 0 && terms.every(term => /^[a-z0-9]+$/.test(term)
    ? tokens.includes(term) : tokens.some(token => token.includes(term)));
}

function parseYouTubeViews(value) {
  const text = String(value || '').toLowerCase().replace(/\u00a0/g, ' ');
  const match = text.match(/(?:การดู\s*)?(\d[\d,.]*)\s*(พัน|หมื่น|แสน|ล้าน|พันล้าน|[kmb])?\s*(?:ครั้ง|views?)(?![a-z])/i);
  if (!match) return null;
  const unit = match[2] || '';
  const number = Number(unit ? match[1].replace(/,/g, '') : match[1].replace(/[,.]/g, ''));
  const scale = {k:1000,m:1000000,b:1000000000,'พัน':1000,'หมื่น':10000,'แสน':100000,'ล้าน':1000000,'พันล้าน':1000000000}[unit] || 1;
  return Number.isFinite(number) && number >= 0 ? Math.round(number * scale) : null;
}

function buildSelectFirstResultScript(input) {
  return `(() => {
    const input = ${JSON.stringify(input).replace(/</g, "\\u003c")};
    const titleMatches = ${musicTitleMatches.toString()};
    const readViews = ${parseYouTubeViews.toString()};
    const normalize = (value) => String(value || '')
      .toLocaleLowerCase()
      .replace(/official\\s*(?:music\\s*)?(?:video|mv)|music\\s*video|mv/gi, ' ')
      .replace(/[^a-z0-9\\u0E00-\\u0E7F]+/gi, ' ')
      .replace(/\\s+/g, ' ')
      .trim();
    const query = normalize(input.query);
    const unwanted = /\\bcover\\b|karaoke|คาราโอเกะ|reaction|รีแอ็ก|เนื้อเพลง|lyrics?|sped\\s*up|slowed|remix|แสดงสด|live\\s*(?:session|cover)/i;
    const official = /\\bofficial\\b|\\bmv\\b|official music video|มิวสิกวิดีโอ/i;
    const candidates = [...document.querySelectorAll('ytd-video-renderer, yt-lockup-view-model')].slice(0, 30);
    const heading = item => item.querySelector('#video-title') || item.querySelector('a.yt-lockup-metadata-view-model__title');
    const results = candidates.filter((item) => {
      const title = (heading(item)?.textContent || '').toLowerCase();
      return title && !/\\bshorts\\b|live now|กำลังถ่ายทอดสด/i.test(title)
        && (input.randomizeTop || input.genericMusicRequest || titleMatches(input.query, title));
    }).map((item, index) => {
      const rawTitle = heading(item)?.textContent || '';
      const title = normalize(rawTitle);
      const phraseMatch = query && title.includes(query) ? 100 : 0;
      const startsWithTitle = query && title.startsWith(query) ? 20 : 0;
      const officialBonus = official.test(rawTitle) ? 25 : 0;
      const unwantedPenalty = unwanted.test(rawTitle) && !unwanted.test(input.query || '') ? 100 : 0;
      const metadata = item.querySelector('#metadata-line') || item.querySelector('yt-content-metadata-view-model');
      const views = readViews(metadata?.textContent || heading(item)?.getAttribute?.('aria-label') || '');
      return { item, index, views, unwantedPenalty, score: phraseMatch + startsWithTitle + officialBonus };
    }).filter(result => result.unwantedPenalty === 0).sort((a, b) =>
      Number(b.views !== null) - Number(a.views !== null) || (b.views || 0) - (a.views || 0) || b.score - a.score || a.index - b.index);
    if (!results.length && candidates.some(item => heading(item)?.textContent?.trim())) {
      return JSON.stringify({ok:false,stage:'no-title-match'});
    }
    if(input.requireViewCounts && !input.allowUnknownViews && results.length && results.every(item => item.views === null)) {
      return JSON.stringify({ok:false,stage:'view-count-loading'});
    }
    const choice = ${Boolean(input.randomizeTop)} && results.length > 1
      ? results[Math.floor(Math.random() * Math.min(results.length, 5))]
      : results[0];
    const selected = choice?.item;
    const link = selected?.querySelector('a#video-title, a#thumbnail') || selected?.querySelector('a.yt-lockup-metadata-view-model__title');
    if (!link) return JSON.stringify({ ok: false, stage: 'search-loading' });
    const target = new URL(link.href, location.href);
    if (target.protocol !== 'https:' || !['www.youtube.com','youtube.com','m.youtube.com'].includes(target.hostname) ||
        target.pathname !== '/watch' || !/^[A-Za-z0-9_-]{11}$/.test(target.searchParams.get('v') || '') || target.username || target.password) {
      return JSON.stringify({ok:false,stage:'invalid-video-target'});
    }
    target.searchParams.delete('list');
    target.searchParams.delete('start_radio');
    target.searchParams.set('autoplay', '1');
    location.href = target.toString();
    return JSON.stringify({ ok: true, stage: 'navigating', title: heading(selected)?.textContent?.trim() || '',
      selectedVideoId:target.searchParams.get('v'), selectedViews:choice.views, comparedCandidates:results.length,
      selection:choice.views === null ? 'relevance_without_view_count' : 'highest_observed_views_among_relevant_results' });
  })()`;
}

function buildPlayCurrentVideoScript(input) { return `(() => {
  const input = ${JSON.stringify(input).replace(/</g, "\\u003c")};
  const titleMatches = ${musicTitleMatches.toString()};
  if (!/youtube\\.com\\/watch/i.test(location.href)) {
    return JSON.stringify({ ok: false, stage: 'navigation-loading' });
  }
  const media = document.querySelector('video');
  if (!media) return JSON.stringify({ ok: false, stage: 'player-loading' });
  const player = document.querySelector('#movie_player');
  if (player?.classList?.contains('ad-showing')) return JSON.stringify({ ok: false, stage: 'advertisement' });
  const read = (callback) => { try { return callback(); } catch { return undefined; } };
  const data = read(() => player?.getVideoData?.());
  const videoId = location.href.match(/[?&]v=([^&#]+)/)?.[1];
  if(input.expectedVideoId && input.expectedVideoId !== videoId) return JSON.stringify({ok:false,stage:'selected-video-changed'});
  const watch = document.querySelector('ytd-watch-flexy');
  const response = read(() => player?.getPlayerResponse?.())?.videoDetails;
  const watchDetails = read(() => watch?.playerData?.videoDetails);
  const micro = document.querySelector('[itemtype="http://schema.org/VideoObject"], [itemtype="https://schema.org/VideoObject"]');
  const schemaUrl = read(() => micro?.querySelector('[itemprop="url"]')?.getAttribute('content'));
  const schemaId = String(schemaUrl || '').match(/[?&]v=([^&#]+)/)?.[1];
  const watchId = read(() => watch?.getAttribute?.('video-id'));
  const watchTitle = read(() => watch?.querySelector?.('ytd-watch-metadata h1 yt-formatted-string, ytd-watch-metadata h1'));
  const visibleWatch = watch?.isConnected !== false && !read(() => watch?.hasAttribute?.('hidden'));
  // Each fallback must supply its own matching ID and title. Page titles and URLs
  // alone can belong to the previous video during YouTube's in-page navigation.
  const sources = [
    { id: data?.video_id, title: data?.title },
    { id: response?.videoId, title: response?.title },
    { id: watchDetails?.videoId, title: watchDetails?.title },
    { id: read(() => micro?.querySelector('[itemprop="videoId"]')?.getAttribute('content')),
      title: read(() => micro?.querySelector('[itemprop="name"]')?.getAttribute('content')) },
    { id: schemaId, title: read(() => micro?.querySelector('[itemprop="name"]')?.getAttribute('content')) },
    { id: visibleWatch ? watchId : undefined, title: watchTitle?.textContent },
  ];
  const observed = sources.find(item => item.id === videoId && String(item.title || '').trim());
  const selectedTitle = String(observed?.title || '').trim();
  const stalePlayer = [data?.video_id, response?.videoId, watchId].some(id => id && id !== videoId);
  if (stalePlayer) return JSON.stringify({ ok: false, stage: 'metadata-loading' });
  if (selectedTitle && input.query && !input.randomizeTop && !input.genericMusicRequest && !titleMatches(input.query, selectedTitle)) {
    return JSON.stringify({ ok: false, stage: 'title-mismatch', selectedTitle, videoId });
  }
  media.muted = false;
  // Play is idempotent. Never click a play/pause toggle or send Space:
  // a late autoplay transition could turn either into a pause command.
  if (media.paused || media.ended) {
    const attempt = media.play();
    if (attempt && typeof attempt.catch === 'function') attempt.catch(() => {});
  }
  if (!selectedTitle || !videoId) return JSON.stringify({ ok: false, stage: 'metadata-loading' });
  const audible = !media.muted && (typeof media.volume !== 'number' || media.volume > 0);
  const playing = !media.paused && !media.ended && !media.seeking && media.readyState >= 2 && audible;
  return JSON.stringify({
    ok: playing,
    stage: !audible ? 'player-muted' : playing ? 'playing' : 'playback-blocked',
    currentTime: media.currentTime || 0,
    selectedTitle, videoId
  });
})()`; }

const PLAY_CURRENT_VIDEO_SCRIPT = buildPlayCurrentVideoScript({});

async function startYouTubePlayback({ execute, input, searchResults, wait = delay }) {
  let selectionEvidence = {};
  const playbackInput = {...input, expectedVideoId:String(input.url || '').match(/[?&]v=([A-Za-z0-9_-]{11})(?:&|$)/)?.[1]};
  const inspect = async (script) => {
    try {
      const raw = await execute(script);
      if (raw === '__NIVA_NO_YOUTUBE_TAB__') return {ok:false,stage:'tab-unavailable'};
      return parseResult(raw);
    } catch (error) {
      const message = String(error?.message || error);
      const permission = /JavaScript from Apple Events|not authorized|not permitted|-1743|Allow JavaScript|อนุญาต/i.test(message);
      return {ok:false,stage:permission ? 'permission-required' : 'browser-error'};
    }
  };
  const failure = (stage) => ({ok:false,stage,message: {
    'permission-required': 'Chrome ยังไม่อนุญาตให้ควบคุมตัวเล่นค่ะ ตรวจสิทธิ์ Automation ของ NIVA และเปิด Chrome > View > Developer > Allow JavaScript from Apple Events แล้วลองใหม่ค่ะ',
    'tab-unavailable': 'ไม่พบแท็บ YouTube ที่เปิดไว้ค่ะ อาจถูกปิดหรือย้ายไปแล้ว กรุณาสั่งเปิดเพลงใหม่ค่ะ',
    'browser-error': 'ติดต่อกับตัวเล่นใน Chrome ไม่สำเร็จค่ะ จึงยังยืนยันการเล่นเพลงไม่ได้',
    'advertisement': 'YouTube ยังแสดงโฆษณาค่ะ จึงยังยืนยันว่าเพลงเริ่มเล่นแล้วไม่ได้',
    'metadata-loading': 'เปิดหน้า YouTube แล้วค่ะ แต่ยังอ่านข้อมูลยืนยันชื่อเพลงและการเล่นไม่ครบ จึงยังไม่บอกว่าเล่นสำเร็จ และจะไม่เปิดซ้ำค่ะ',
    'player-muted': 'ตัวเล่น YouTube ปิดระดับเสียงอยู่ค่ะ จึงยังไม่ยืนยันว่าได้ยินเพลงแล้ว',
    'playback-stalled': 'เปิดวิดีโอแล้วแต่เวลาเล่นยังไม่เดินค่ะ อาจกำลังโหลดหรือเน็ตสะดุด ยังไม่ยืนยันว่าเพลงเริ่มเล่นแล้ว',
    'playback-blocked': 'YouTube ยังหยุดอยู่หรือไม่อนุญาตให้เล่นอัตโนมัติค่ะ ลองกดเล่นในแท็บ YouTube หนึ่งครั้งก่อนนะคะ',
    'player-loading': 'YouTube ยังโหลดตัวเล่นไม่เสร็จค่ะ จึงยังยืนยันการเล่นไม่ได้',
    'navigation-loading': 'แท็บ YouTube ยังไม่ถึงหน้าวิดีโอค่ะ จึงยังยืนยันการเล่นไม่ได้',
    'selected-video-changed': 'วิดีโอเปลี่ยนไปจากคลิปที่เลือกค่ะ ยังไม่สั่งเล่นคลิปอื่นแทน',
    'invalid-video-target': 'ผลค้นหาไม่ได้ชี้ไปยังวิดีโอ YouTube ที่ตรวจสอบได้ค่ะ',
  }[stage] || 'ยังตรวจยืนยันการเล่นเพลงจาก YouTube ไม่ได้ค่ะ'});
  const terminal = result => ['permission-required','tab-unavailable','browser-error','selected-video-changed','invalid-video-target'].includes(result.stage);
  if (searchResults) {
    let navigated = false;
    for (let attempt = 0; attempt < 16; attempt += 1) {
      const selectionScript = buildSelectFirstResultScript({...input,requireViewCounts:true,allowUnknownViews:attempt>=6});
      const result = await inspect(selectionScript);
      if (terminal(result)) return failure(result.stage);
      if (result.stage === 'no-title-match') return {ok:false,stage:'no-title-match',message:input.musicRequestKind === 'artist'
        ? `ยังไม่พบวิดีโอที่ยืนยันว่าเป็นเพลงของ ${String(input.query || '').slice(0,200)} ค่ะ ระบุชื่อเพลงเพิ่มได้ไหมคะ`
        : `ยังไม่พบเพลงชื่อ ${String(input.query || '').slice(0,200)} ที่ตรงกันค่ะ บอกชื่อศิลปินเพิ่มได้ไหมคะ`};
      if (result.ok && result.stage === "navigating") {
        selectionEvidence = {selectedViews:result.selectedViews, comparedCandidates:result.comparedCandidates, selection:result.selection};
        playbackInput.expectedVideoId = result.selectedVideoId;
        navigated = true;
        break;
      }
      await wait(500);
    }
    if (!navigated) {
      return { ok: false, stage: "search-timeout", message: "โหลดผลค้นหา YouTube ไม่ทัน" };
    }
    await wait(900);
  }

  let lastStage = 'playback-timeout';
  let previousPlayback = null;
  for (let attempt = 0; attempt < 18; attempt += 1) {
    const result = await inspect(buildPlayCurrentVideoScript(playbackInput));
    if (terminal(result)) return failure(result.stage);
    lastStage = result.stage || 'playback-timeout';
    if (result.stage === 'title-mismatch') return {ok:false,stage:'title-mismatch',message:`ชื่อวิดีโอไม่ตรงกับเพลงที่ขอค่ะ พบ ${result.selectedTitle} จึงยังไม่ยืนยันว่าเปิดเพลงถูกต้อง`};
    if (result.ok && result.stage === "playing" && result.selectedTitle && result.videoId) {
      if (previousPlayback?.videoId === result.videoId && previousPlayback.selectedTitle === result.selectedTitle &&
          Number.isFinite(result.currentTime) && result.currentTime > previousPlayback.currentTime + 0.05) {
        return { ok: true, stage: "playing", selectedTitle: String(result.selectedTitle), videoId: String(result.videoId), ...selectionEvidence };
      }
      previousPlayback = result;
      lastStage = 'playback-stalled';
    } else {
      previousPlayback = null;
    }
    await wait(500);
  }

  return failure(lastStage);
}

module.exports = {
  PLAY_CURRENT_VIDEO_SCRIPT,
  buildSelectFirstResultScript,
  parseResult,
  startYouTubePlayback,
  buildPlayCurrentVideoScript,
  musicTitleMatches,
  parseYouTubeViews,
};
