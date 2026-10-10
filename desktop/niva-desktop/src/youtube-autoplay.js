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

function buildSelectFirstResultScript(input) {
  return `(() => {
    const input = ${JSON.stringify(input).replace(/</g, "\\u003c")};
    const normalize = (value) => String(value || '')
      .toLocaleLowerCase()
      .replace(/official\\s*(?:music\\s*)?(?:video|mv)|music\\s*video|mv/gi, ' ')
      .replace(/[^a-z0-9\\u0E00-\\u0E7F]+/gi, ' ')
      .replace(/\\s+/g, ' ')
      .trim();
    const query = normalize(input.query);
    const unwanted = /\\bcover\\b|karaoke|คาราโอเกะ|reaction|รีแอ็ก|เนื้อเพลง|lyrics?|sped\\s*up|slowed|remix|แสดงสด|live\\s*(?:session|cover)/i;
    const official = /\\bofficial\\b|\\bmv\\b|official music video|มิวสิกวิดีโอ/i;
    const results = [...document.querySelectorAll('ytd-video-renderer')].filter((item) => {
      const title = (item.querySelector('#video-title')?.textContent || '').toLowerCase();
      const badge = (item.textContent || '').toLowerCase();
      return title && !badge.includes('shorts') && !badge.includes('live now') && !badge.includes('mix');
    }).slice(0, 10).map((item, index) => {
      const rawTitle = item.querySelector('#video-title')?.textContent || '';
      const title = normalize(rawTitle);
      const phraseMatch = query && title.includes(query) ? 100 : 0;
      const startsWithTitle = query && title.startsWith(query) ? 20 : 0;
      const officialBonus = official.test(rawTitle) ? 25 : 0;
      const unwantedPenalty = unwanted.test(rawTitle) ? 100 : 0;
      return { item, index, score: phraseMatch + startsWithTitle + officialBonus - unwantedPenalty };
    }).sort((a, b) => b.score - a.score || a.index - b.index);
    const selected = ${Boolean(input.randomizeTop)} && results.length > 1
      ? results[Math.floor(Math.random() * Math.min(results.length, 5))]?.item
      : results[0]?.item;
    const link = selected?.querySelector('a#video-title, a#thumbnail');
    if (!link) return JSON.stringify({ ok: false, stage: 'search-loading' });
    const target = new URL(link.href, location.href);
    target.searchParams.delete('list');
    target.searchParams.delete('start_radio');
    target.searchParams.set('autoplay', '1');
    location.href = target.toString();
    return JSON.stringify({ ok: true, stage: 'navigating', title: link.textContent?.trim() || '' });
  })()`;
}

const PLAY_CURRENT_VIDEO_SCRIPT = `(() => {
  if (!/youtube\\.com\\/watch/i.test(location.href)) {
    return JSON.stringify({ ok: false, stage: 'navigation-loading' });
  }
  const media = document.querySelector('video');
  if (!media) return JSON.stringify({ ok: false, stage: 'player-loading' });
  media.muted = false;
  const playButton = document.querySelector('.ytp-large-play-button');
  if (playButton && !playButton.closest('.ytp-autohide')) playButton.click();
  const attempt = media.play();
  if (attempt && typeof attempt.catch === 'function') attempt.catch(() => {});
  return JSON.stringify({
    ok: !media.paused && media.readyState >= 2,
    stage: !media.paused ? 'playing' : 'playback-blocked',
    currentTime: media.currentTime || 0
  });
})()`;

async function startYouTubePlayback({ execute, input, searchResults, fallback, wait = delay }) {
  let selectedTitle = "";
  if (searchResults) {
    let navigated = false;
    const selectionScript = buildSelectFirstResultScript(input);
    for (let attempt = 0; attempt < 16; attempt += 1) {
      const result = parseResult(await execute(selectionScript).catch(() => ""));
      if (result.ok && result.stage === "navigating") {
        navigated = true;
        selectedTitle = String(result.title || "");
        break;
      }
      await wait(500);
    }
    if (!navigated) {
      return { ok: false, stage: "search-timeout", message: "โหลดผลค้นหา YouTube ไม่ทัน" };
    }
    await wait(900);
  }

  for (let attempt = 0; attempt < 18; attempt += 1) {
    const result = parseResult(await execute(PLAY_CURRENT_VIDEO_SCRIPT).catch(() => ""));
    if (result.ok && result.stage === "playing") {
      return { ok: true, stage: "playing", selectedTitle };
    }
    await wait(500);
  }

  if (fallback) {
    await fallback();
    for (let attempt = 0; attempt < 6; attempt += 1) {
      await wait(400);
      const result = parseResult(await execute(PLAY_CURRENT_VIDEO_SCRIPT).catch(() => ""));
      if (result.ok && result.stage === "playing") {
        return { ok: true, stage: "playing", selectedTitle, fallback: true };
      }
    }
  }

  return { ok: false, stage: "playback-timeout", message: "YouTube เปิดวิดีโอแล้วแต่ยังเริ่มเล่นไม่ได้" };
}

module.exports = {
  PLAY_CURRENT_VIDEO_SCRIPT,
  buildSelectFirstResultScript,
  parseResult,
  startYouTubePlayback,
};
