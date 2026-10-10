const {
  app,
  BrowserWindow,
  Menu,
  Notification,
  Tray,
  dialog,
  globalShortcut,
  ipcMain,
  nativeImage,
  powerSaveBlocker,
  session,
  shell,
  systemPreferences,
  safeStorage,
} = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const { spawn } = require("node:child_process");
const { execFile } = require("node:child_process");
const { AsyncLocalStorage } = require("node:async_hooks");
const { createHash, randomUUID } = require("node:crypto");
const browserRuns = new Map();
const browserRunContext = new AsyncLocalStorage();
const { EffectReceipts } = require("./effect-receipts");
function claimDesktopEffect(value) {
  return new EffectReceipts(path.join(app.getPath("userData"), "effect-receipts")).claim(value);
}
const { parseInstagramNotifications } = require("./social-notifications");
const { assessTemperature, parseMacmonTemperature, parsePowermetricsTemperature } = require("./system-temperature");
const { composeWeatherSpeech } = require("./weather-speech");
const { cloudMotionFromWind } = require("./weather-motion");
const { startYouTubePlayback } = require("./youtube-autoplay");
const { activateChromeTabScript } = require("./chrome-tab-script");
const { BROWSERS, sanitizeForegroundContext } = require("./foreground-context");
let contextAwarenessEnabled = false;
let contextAwarenessEpoch = 0;
let lastOwnerContext = null;

// Chromium keeps the local Shape Detection API behind this switch on some macOS builds.
app.commandLine.appendSwitch("enable-experimental-web-platform-features");

const dashboardUrl = process.env.NIVA_DASHBOARD_URL || "";
const BACKEND_PROTOCOL_VERSION = "2026-10-07-longdo-traffic-v10";
let backendUrl = process.env.NIVA_BACKEND_URL || "http://127.0.0.1:8000";
const projectRoot = path.resolve(__dirname, "../../..");
const backendDirectory = path.join(projectRoot, "backend");
const dashboardCandidates = [
  path.join(process.resourcesPath, "frontend", "out", "index.html"),
  path.join(projectRoot, "frontend", "out", "index.html"),
];
let backendProcess = null;
let mainWindow = null;
let tray = null;
let isQuitting = false;
let backgroundBlockerId = null;
let backgroundAssistantEnabled = true;
let doNotDisturbEnabled = false;
let speechOutputMuted = false;
let batteryTimer = null;
let reminderTimer = null;
let desktopContextTimer = null;
let socialNotificationTimer = null;
let socialPermissionWarningShown = false;
let socialNotificationsEnabled = true;
let environmentalAlertTimer = null;
let environmentalHazardTimer = null;
let batteryAlertLevel = null;
let lastBatteryPromptLevel = null;
let previousBatteryState = null;
let fullChargeNagSuppressed = false;
let lastFullChargeNagAt = 0;
let fullChargeNagCount = 0;
let presenceLastSeenAt = 0;
let presenceAbsentSince = 0;
let presenceObservedAt = 0;
let presenceGreetingReady = false;
let presenceDepartureAnnounced = false;
let lastPresenceLine = "";

const BATTERY_POLL_MS = 60_000;
const SOCIAL_NOTIFICATION_POLL_MS = 5_000;
const ENVIRONMENTAL_ALERT_POLL_MS = 30 * 60_000;
const ENVIRONMENTAL_HAZARD_POLL_MS = 2 * 60_000;
const REMINDER_POLL_MS = 10_000;
const PRESENCE_ABSENCE_MS = 8_000;
const PRESENCE_GREETING_COOLDOWN_MS = 30_000;
let lastPresenceGreetingAt = 0;
let lastDesktopContext = null;
let lastMorningBriefingDate = "";
let nativeSpeechProcess = null;
let nativeSpeechQueue = Promise.resolve({ ok: true });
let nativeSpeechGeneration = 0;
let nativeSpeechActivityCount = 0;
let protectedSocialSpeechPending = 0;
let musicBrowserSession = null;
const managedBrowserTabs = new Map();
let managedBrowserNavigation = [];
let activityState = {
  dateKey: "",
  appName: "",
  startedAt: 0,
  totals: {},
  lastBreakAlertAt: 0,
  lastGithubAlertAt: 0,
};
const seenSocialNotifications = new Set();
const seenEnvironmentalAlerts = new Set();
let environmentalState = {
  enabled: true,
  location: { latitude: 13.7563, longitude: 100.5018, accuracy: 25_000 },
  locationLabel: "กรุงเทพมหานคร",
  lastForecast: null,
  lastCheckedAt: null,
  rainAlertActive: false,
  lastForecastAnnouncedAt: 0,
};

function readProjectEnv(name) {
  if (process.env[name]) return process.env[name];
  try {
    const content = fs.readFileSync(path.join(backendDirectory, ".env"), "utf8");
    const line = content.split(/\r?\n/).find((item) => item.trim().startsWith(`${name}=`));
    return line ? line.slice(line.indexOf("=") + 1).trim().replace(/^['"]|['"]$/g, "") : "";
  } catch {
    return "";
  }
}

function voiceLogPath() {
  return path.join(app.getPath("userData"), "niva-voice.log");
}

function writeVoiceDiagnostic(payload = {}) {
  const entry = require("./voice-diagnostic").safeVoiceDiagnostic(payload);
  try {
    const path = voiceLogPath();
    if (fs.existsSync(path) && fs.statSync(path).size > 1024 * 1024) fs.renameSync(path, `${path}.previous`);
    fs.appendFileSync(voiceLogPath(), `${JSON.stringify(entry)}\n`, "utf8");
  } catch (error) {
    console.error("Unable to write NIVA voice diagnostic", error);
    return { ok: false, path: voiceLogPath() };
  }
  return { ok: true, path: voiceLogPath() };
}

function runAppleScript(script) {
  return runNativeCommand("osascript", ["-e", script]);
}

function runNativeCommand(file, args) {
  return new Promise((resolve, reject) => {
    const run = browserRunContext.getStore();
    if (run?.cancelled) return reject(new Error("Browser run cancelled"));
    const child = execFile(file, args, { timeout: 15000 }, (error, stdout, stderr) => {
      run?.children.delete(child);
      if (run?.cancelled) return reject(new Error("Browser run cancelled; inspect state before retrying"));
      if (error) {
        reject(new Error(String(stderr || error.message).trim()));
        return;
      }
      resolve(String(stdout || "").trim());
    });
    run?.children.add(child);
  });
}

async function browserTarget(browserApp) {
  if (!BROWSERS.has(browserApp) || browserApp === "Safari") throw new Error("A Chromium browser is required for pinned actions");
  const raw = await runAppleScript(`tell application ${JSON.stringify(browserApp)}\nreturn (id of front window as text) & "|||" & (id of active tab of front window as text) & "|||" & (URL of active tab of front window)\nend tell`);
  const [windowId, tabId, ...url] = raw.split("|||");
  const target = { browserApp, windowId: Number(windowId), tabId: Number(tabId), urlDigest: createHash("sha256").update(url.join("|||")).digest("hex") };
  Object.defineProperty(target, "rawURL", { value: url.join("|||"), enumerable: false });
  return target;
}

function managedBrowserTabKey(windowId, tabId) {
  return `${Number(windowId)}:${Number(tabId)}`;
}

function browserDomain(url) {
  try {
    return new URL(String(url || "")).hostname.replace(/^www\./i, "");
  } catch {
    return "";
  }
}

function rememberManagedBrowserTab({ windowId, tabId, url = "", title = "" }) {
  const key = managedBrowserTabKey(windowId, tabId);
  const previous = managedBrowserTabs.get(key);
  const now = new Date().toISOString();
  const next = {
    windowId: Number(windowId),
    tabId: Number(tabId),
    url: String(url || previous?.url || "").slice(0, 2_000),
    title: String(title || previous?.title || "").replace(/[\r\n]+/g, " ").slice(0, 300),
    openedAt: previous?.openedAt || now,
    lastObservedAt: now,
  };
  managedBrowserTabs.set(key, next);
  if (!previous || previous.url !== next.url || previous.title !== next.title) {
    managedBrowserNavigation = [...managedBrowserNavigation, {
      title: next.title,
      url: next.url,
      domain: browserDomain(next.url),
      observedAt: now,
    }].slice(-24);
  }
  while (managedBrowserTabs.size > 20) {
    managedBrowserTabs.delete(managedBrowserTabs.keys().next().value);
  }
  return next;
}

async function inspectManagedBrowserTabs() {
  if (process.platform !== "darwin" || managedBrowserTabs.size === 0) return [];
  const inspected = await Promise.all([...managedBrowserTabs.values()].map(async (tab) => {
    const script = `tell application "Google Chrome"\nset targetWindow to first window whose id is ${Number(tab.windowId)}\nset targetTab to first tab of targetWindow whose id is ${Number(tab.tabId)}\nreturn (title of targetTab) & (ASCII character 31) & (URL of targetTab)\nend tell`;
    try {
      const raw = await runAppleScript(script);
      const separator = raw.indexOf("\u001f");
      const title = separator >= 0 ? raw.slice(0, separator) : "";
      const url = separator >= 0 ? raw.slice(separator + 1) : raw;
      return rememberManagedBrowserTab({ ...tab, title, url });
    } catch {
      managedBrowserTabs.delete(managedBrowserTabKey(tab.windowId, tab.tabId));
      if (musicBrowserSession?.windowId === tab.windowId && musicBrowserSession?.tabId === tab.tabId) {
        musicBrowserSession = null;
      }
      return null;
    }
  }));
  return inspected.filter(Boolean).map((tab) => ({ ...tab, domain: browserDomain(tab.url) }));
}

async function confirmBrowserAction(action, input) {
  if (!["browser.click_text", "browser.fill"].includes(action)) return true;
  const detail = action === "browser.fill"
    ? `กรอก “${String(input.value || "").slice(0, 120)}” ในช่อง “${String(input.field || "").slice(0, 80)}”`
    : `คลิก “${String(input.text || "").slice(0, 120)}”`;
  const options = {
    type: "question",
    title: "อนุญาตให้ NIVA ควบคุม Chrome?",
    message: "ตรวจสอบคำสั่งก่อนให้ NIVA ทำงานบนหน้าเว็บ",
    detail,
    buttons: ["ยกเลิก", "อนุญาต"],
    defaultId: 1,
    cancelId: 0,
    noLink: true,
  };
  const result = mainWindow && !mainWindow.isDestroyed()
    ? await dialog.showMessageBox(mainWindow, options)
    : await dialog.showMessageBox(options);
  return result.response === 1;
}

async function runChromeJavaScript(source, browserApp = "Google Chrome") {
  const pinned = browserRunContext.getStore()?.target;
  if (pinned) {
    const current = await browserTarget(pinned.browserApp);
    if (JSON.stringify(current) !== JSON.stringify(pinned)) throw new Error("Browser target changed; submit the command again");
    browserApp = pinned.browserApp;
    source = `(() => { if (location.href !== ${JSON.stringify(pinned.rawURL)}) return JSON.stringify({ok:false, message:"Browser URL changed; submit again"}); return (${source}); })()`;
  }
  if (!BROWSERS.has(browserApp)) throw new Error("Unsupported foreground browser");
  const execute = pinned
    ? `execute (first tab of (first window whose id is ${pinned.windowId}) whose id is ${pinned.tabId}) javascript ${JSON.stringify(source)}`
    : browserApp === "Safari"
    ? `do JavaScript ${JSON.stringify(source)} in current tab of front window`
    : `execute active tab of front window javascript ${JSON.stringify(source)}`;
  const script = `tell application ${JSON.stringify(browserApp)}\nif not (exists front window) then error "Browser has no open window"\nset resultText to ${execute}\nreturn resultText\nend tell`;
  try {
    return await runAppleScript(script);
  } catch (error) {
    const message = String(error?.message || error);
    if (/JavaScript from Apple Events|Apple Events/i.test(message)) {
      throw new Error("เปิด Chrome > View > Developer > Allow JavaScript from Apple Events ก่อน แล้วลองใหม่อีกครั้ง");
    }
    throw error;
  }
}

async function runMusicTabJavaScript(source) {
  if (!musicBrowserSession) return "__NIVA_NO_YOUTUBE_TAB__";
  const { windowId, tabId } = musicBrowserSession;
  const activateTab = activateChromeTabScript("musicWindow", "musicTab");
  const script = `tell application "Google Chrome"\nset musicWindow to first window whose id is ${Number(windowId)}\nset musicTab to first tab of musicWindow whose id is ${Number(tabId)}\n${activateTab}\nset index of musicWindow to 1\nactivate\nset resultText to execute musicTab javascript ${JSON.stringify(source)}\nreturn resultText\nend tell`;
  try {
    return await runAppleScript(script);
  } catch (error) {
    const message = String(error?.message || error);
    if (/can't get|invalid index|no open window|no longer available|-1728|-2700/i.test(message)) {
      musicBrowserSession = null;
      return "__NIVA_NO_YOUTUBE_TAB__";
    }
    throw error;
  }
}

async function focusMusicTab() {
  if (!musicBrowserSession) return "__NIVA_NO_YOUTUBE_TAB__";
  const { windowId, tabId } = musicBrowserSession;
  const activateTab = activateChromeTabScript("musicWindow", "musicTab");
  const rememberedScript = `tell application "Google Chrome"
if not running then return "__NIVA_NO_YOUTUBE_TAB__"
set musicWindow to first window whose id is ${Number(windowId)}
set musicTab to first tab of musicWindow whose id is ${Number(tabId)}
${activateTab}
set index of musicWindow to 1
activate
return "__NIVA_YOUTUBE_TAB_READY__"
end tell`;
  try {
    return await runAppleScript(rememberedScript);
  } catch (error) {
    const message = String(error?.message || error);
    if (/can't get|invalid index|no open window|no longer available|-1728|-2700/i.test(message)) {
      musicBrowserSession = null;
      return "__NIVA_NO_YOUTUBE_TAB__";
    }
    throw error;
  }
}

async function triggerYouTubePlayFallback() {
  const focused = await focusMusicTab();
  if (focused === "__NIVA_NO_YOUTUBE_TAB__") return false;
  await runAppleScript(`tell application "System Events" to key code 49`).catch(() => "");
  return true;
}

async function adjustYouTubeVolumeWithKeyboard(input) {
  const focused = await focusMusicTab();
  if (focused === "__NIVA_NO_YOUTUBE_TAB__") {
    return { ok: false, message: "ยังไม่พบแท็บ YouTube ที่กำลังเล่นเพลงค่ะ เปิดเพลงก่อนแล้วลองใหม่อีกครั้ง" };
  }

  const hasAbsolute = input.volume != null || input.level != null;
  const requested = Math.max(0, Math.min(100, Number(input.volume ?? input.level ?? 0)));
  const delta = Math.max(-100, Math.min(100, Number(input.delta ?? 0)));
  const direction = hasAbsolute ? "up" : delta >= 0 ? "up" : "down";
  const steps = hasAbsolute
    ? Math.round(requested / 5)
    : Math.max(1, Math.round(Math.abs(delta) / 5));
  const keyCode = direction === "up" ? 126 : 125;
  const reset = hasAbsolute
    ? "repeat 20 times\nkey code 125\ndelay 0.02\nend repeat\n"
    : "";
  const script = `tell application "System Events"
key code 53
${reset}repeat ${Math.min(20, steps)} times
key code ${keyCode}
delay 0.03
end repeat
end tell`;
  await runAppleScript(script);
  const amount = hasAbsolute ? requested : Math.min(100, steps * 5);
  const message = hasAbsolute
    ? `ปรับเสียง YouTube เป็น ${amount} เปอร์เซ็นต์แล้วค่ะ`
    : `${direction === "down" ? "ลด" : "เพิ่ม"}เสียง YouTube ${amount} เปอร์เซ็นต์แล้วค่ะ`;
  return { ok: true, message, fallback: "youtube-keyboard" };
}

async function adjustSystemVolume(input) {
  const hasAbsolute = input.volume != null || input.level != null;
  const requested = Number(input.volume ?? input.level ?? 0);
  const delta = Number(input.delta ?? 0);
  const script = hasAbsolute
    ? `set targetVolume to ${Math.max(0, Math.min(100, requested))}\nset volume output volume targetVolume\nreturn targetVolume`
    : `set currentVolume to output volume of (get volume settings)\nset targetVolume to currentVolume + ${Math.max(-100, Math.min(100, delta))}\nif targetVolume < 0 then set targetVolume to 0\nif targetVolume > 100 then set targetVolume to 100\nset volume output volume targetVolume\nreturn targetVolume`;
  const raw = await runAppleScript(script);
  const volume = Math.max(0, Math.min(100, Number(raw) || 0));
  return { ok: true, volume, fallback: "system", message: `ปรับเสียงเครื่องเป็น ${volume} เปอร์เซ็นต์` };
}

async function openInChrome(url, { musicRequest = false } = {}) {
  if (musicRequest && musicBrowserSession) {
    const { windowId, tabId } = musicBrowserSession;
    const activateTab = activateChromeTabScript("musicWindow", "musicTab");
    const reuseScript = `tell application "Google Chrome"\nset musicWindow to first window whose id is ${Number(windowId)}\nset musicTab to first tab of musicWindow whose id is ${Number(tabId)}\nset URL of musicTab to ${JSON.stringify(url)}\n${activateTab}\nset index of musicWindow to 1\nactivate\nreturn ((id of musicWindow) as text) & "|" & ((id of musicTab) as text)\nend tell`;
    try {
      await runAppleScript(reuseScript);
      musicBrowserSession = { windowId, tabId, url };
      rememberManagedBrowserTab({ windowId, tabId, url });
      return { reused: true, windowId, tabId };
    } catch {
      musicBrowserSession = null;
    }
  }

  const createScript = `tell application "Google Chrome"\nactivate\nif not (exists front window) then make new window\nset targetWindow to front window\nset targetTab to make new tab at end of tabs of targetWindow with properties {URL:${JSON.stringify(url)}}\nset active tab index of targetWindow to (count of tabs of targetWindow)\nreturn ((id of targetWindow) as text) & "|" & ((id of targetTab) as text)\nend tell`;
  const raw = await runAppleScript(createScript);
  const [windowId, tabId] = raw.split("|").map(Number);
  if (musicRequest) musicBrowserSession = { windowId, tabId, url };
  rememberManagedBrowserTab({ windowId, tabId, url });
  return { reused: false, windowId, tabId };
}

async function executeBrowserAction(payload) {
  const action = String(payload?.type || "");
  const input = payload?.input && typeof payload.input === "object" ? payload.input : {};
  if (action === "system.volume") {
    return { action, ...(await adjustSystemVolume(input)) };
  }
  if (action === "browser.navigate_to_url") {
    let url = String(input.url || "").trim();
    if (input.musicRequest && /youtube\.com\/watch\?v=/i.test(url) && !/[?&]autoplay=/.test(url)) {
      url += "&autoplay=1";
    }
    if (!/^https?:\/\//i.test(url)) throw new Error("A valid http(s) URL is required");
    const opened = await openInChrome(url, { musicRequest: Boolean(input.musicRequest) });
    let playback = null;
    const isYouTubeWatch = /youtube\.com\/watch\?v=/i.test(url);
    const isYouTubeSearch = Boolean(input.autoPlayFirst) && /youtube\.com\/results/i.test(url);
    if (input.musicRequest && (isYouTubeWatch || isYouTubeSearch)) {
      playback = await startYouTubePlayback({
        execute: runMusicTabJavaScript,
        input,
        searchResults: isYouTubeSearch,
        fallback: triggerYouTubePlayFallback,
      });
    }
    const verified = Number.isFinite(opened.windowId) && Number.isFinite(opened.tabId);
    const run = browserRunContext.getStore();
    if (verified && run) {
      const target = await browserTarget("Google Chrome");
      if (target.windowId !== opened.windowId || target.tabId !== opened.tabId) throw new Error("Opened browser target changed; inspect the intended tab before continuing");
      run.ownedTarget = target;
    }
    const playbackVerified = !input.musicRequest || (!isYouTubeWatch && !isYouTubeSearch) || Boolean(playback?.ok);
    return {
      ok: verified && playbackVerified,
      verified: verified && playbackVerified,
      action,
      windowId: opened.windowId,
      tabId: opened.tabId,
      reused: opened.reused,
      playbackStarted: Boolean(playback?.ok),
      message: playback?.ok
        ? `เปิดและเริ่มเล่น${playback.selectedTitle ? ` ${playback.selectedTitle}` : "เพลง"}แล้ว`
        : playback?.message || `เปิด ${url}`,
    };
  }
  if (!await confirmBrowserAction(action, input)) {
    return { ok: false, cancelled: true, action, message: "ผู้ใช้ยกเลิกคำสั่งบนเบราว์เซอร์" };
  }

  if (action === "browser.press") {
    throw new Error("Global keystrokes are disabled; use a targeted browser control");
  }

  const data = JSON.stringify(input).replace(/</g, "\\u003c");
  const source = `(() => {
    const input = ${data};
    const norm = (value) => String(value || '').trim().toLocaleLowerCase();
    if (${JSON.stringify(action)} === 'browser.inspect_context') {
      if (document.querySelector('input[type="password"]') || /(?:login|signin|checkout|banking)/i.test(location.pathname)) {
        return JSON.stringify({ok:false, message:'หน้านี้อาจมีข้อมูลลับ จึงไม่อ่านเนื้อหาอัตโนมัติ'});
      }
      const visible = (item) => {
        const style = getComputedStyle(item);
        const rect = item.getBoundingClientRect();
        return style.visibility !== 'hidden' && style.display !== 'none' && rect.width > 0 && rect.height > 0;
      };
      const controlLabel = (item) => String(
        (item.matches('input, textarea, select, [contenteditable]') ? '' : item.innerText)
        || item.getAttribute('aria-label') || item.placeholder || item.name || item.id || ''
      ).replace(/\\s+/g, ' ').trim().slice(0, 160);
      const controls = [...document.querySelectorAll('button, a[href], [role="button"], input:not([type="hidden"]), textarea, select, [contenteditable="true"]')]
        .filter(visible)
        .slice(0, 120)
        .map((item) => ({
          kind: item.matches('input, textarea, select, [contenteditable="true"]') ? 'field' : 'action',
          label: controlLabel(item),
          tag: item.tagName.toLowerCase(),
          type: item.getAttribute('type') || '',
        }))
        .filter((item) => item.label);
      const summary = controls.slice(0, 15).map((item) => (item.kind === 'field' ? 'ช่อง ' : 'ปุ่ม ') + item.label).join(', ');
      const clone = document.body?.cloneNode(true);
      clone?.querySelectorAll('input, textarea, select, [contenteditable], script, style, [hidden], [aria-hidden="true"]').forEach((item) => item.remove());
      const pageText = String(clone?.textContent || '')
        .replace(/\\n{3,}/g, '\\n\\n')
        .trim()
        .slice(0, 14000);
      const headings = [...document.querySelectorAll('h1, h2, h3')]
        .filter(visible)
        .map((item) => controlLabel(item))
        .filter(Boolean)
        .slice(0, 24);
      return JSON.stringify({
        ok: true,
        verified: true,
        title: document.title,
        url: location.href,
        description: document.querySelector('meta[name="description"]')?.content || '',
        selectedText: '',
        pageText,
        headings,
        controls,
        message: summary ? 'พบส่วนควบคุม: ' + summary : 'ไม่พบปุ่มหรือช่องกรอกที่มองเห็นในหน้านี้',
      });
    }
    if (${JSON.stringify(action)} === 'browser.scroll') {
      const amount = Math.max(100, Math.min(Number(input.amount) || 700, 3000));
      window.scrollBy({ top: input.direction === 'up' ? -amount : amount, behavior: 'smooth' });
      return JSON.stringify({ ok: true, message: 'Scrolled ' + (input.direction || 'down') });
    }
    if (${JSON.stringify(action)} === 'browser.go_back') { history.back(); return JSON.stringify({ ok: true, message: 'Went back' }); }
    if (${JSON.stringify(action)} === 'browser.go_forward') { history.forward(); return JSON.stringify({ ok: true, message: 'Went forward' }); }
    if (${JSON.stringify(action)} === 'browser.reload') { location.reload(); return JSON.stringify({ ok: true, message: 'Reloaded' }); }
    if (${JSON.stringify(action)} === 'browser.media_pause') {
      const media = document.querySelector('video, audio');
      if (!media) return JSON.stringify({ ok: false, message: 'ไม่พบวิดีโอหรือเสียงในหน้านี้' });
      media.pause(); return JSON.stringify({ ok: true, message: 'หยุดสื่อชั่วคราว' });
    }
    if (${JSON.stringify(action)} === 'browser.media_play') {
      const media = document.querySelector('video, audio');
      if (!media) return JSON.stringify({ ok: false, message: 'ไม่พบเพลงหรือวิดีโอในหน้านี้' });
      media.play(); return JSON.stringify({ ok: true, message: 'เล่นสื่อต่อแล้ว' });
    }
    if (${JSON.stringify(action)} === 'browser.media_volume') {
      const media = document.querySelector('video, audio');
      if (!media) return JSON.stringify({ ok: false, message: 'ไม่พบเพลงหรือวิดีโอในหน้านี้' });
      const currentPercent = Math.round(media.volume * 100);
      const requested = input.delta == null
        ? Number(input.volume ?? input.level ?? 30)
        : currentPercent + Number(input.delta);
      media.volume = Math.max(0, Math.min(1, requested > 1 ? requested / 100 : requested));
      media.muted = false;
      const title = document.title.replace(/\s*-\s*YouTube\s*$/i, '').trim();
      return JSON.stringify({ ok: true, message: 'ปรับเสียงเพลง “' + (title || 'แท็บที่นีว่าเปิด') + '” เป็น ' + Math.round(media.volume * 100) + ' เปอร์เซ็นต์' });
    }
    if (${JSON.stringify(action)} === 'browser.click_text') {
      const wanted = norm(input.text);
      const nodes = [...document.querySelectorAll('button, a, [role="button"], input[type="button"], input[type="submit"]')];
      const node = nodes.find((item) => norm(item.innerText || item.value || item.getAttribute('aria-label')) === wanted)
        || nodes.find((item) => norm(item.innerText || item.value || item.getAttribute('aria-label')).includes(wanted));
      if (!node) return JSON.stringify({ ok: false, message: 'ไม่พบปุ่มหรือลิงก์: ' + input.text });
      node.scrollIntoView({ block: 'center' }); node.click();
      return JSON.stringify({ ok: true, verified: true, clicked: true, message: 'คลิก ' + input.text });
    }
    if (${JSON.stringify(action)} === 'browser.fill') {
      const wanted = norm(input.field);
      const fields = [...document.querySelectorAll('input:not([type="hidden"]), textarea, [contenteditable="true"]')];
      const labelText = (item) => {
        const label = item.labels && item.labels[0];
        return [label?.innerText, item.name, item.id, item.placeholder, item.getAttribute('aria-label')].map(norm).join(' ');
      };
      const field = fields.find((item) => labelText(item).includes(wanted));
      if (!field) return JSON.stringify({ ok: false, message: 'ไม่พบช่อง: ' + input.field });
      field.focus();
      if (field.isContentEditable) field.textContent = String(input.value || ''); else field.value = String(input.value || '');
      field.dispatchEvent(new Event('input', { bubbles: true }));
      field.dispatchEvent(new Event('change', { bubbles: true }));
      const currentValue = field.isContentEditable ? field.textContent : field.value;
      const verified = currentValue === String(input.value || '');
      return JSON.stringify({ ok: verified, verified, filled: true, message: 'กรอกช่อง ' + input.field });
    }
    return JSON.stringify({ ok: false, message: 'Unsupported browser action' });
  })()`;
  if (action === "browser.music_close") {
    if (!musicBrowserSession) return { ok: true, action, message: "ไม่มีแท็บเพลงที่เปิดอยู่" };
    const { windowId, tabId } = musicBrowserSession;
    await runAppleScript(`tell application "Google Chrome"\nset musicWindow to first window whose id is ${Number(windowId)}\nclose (first tab of musicWindow whose id is ${Number(tabId)})\nend tell`).catch(() => "");
    managedBrowserTabs.delete(managedBrowserTabKey(windowId, tabId));
    musicBrowserSession = null;
    return { ok: true, action, message: "ปิดแท็บเพลงแล้ว" };
  }

  const mediaAction = action.startsWith("browser.media_");
  let raw;
  try {
    raw = mediaAction ? await runMusicTabJavaScript(source) : await runChromeJavaScript(source, action === "browser.inspect_context" ? input.browserApp || "Google Chrome" : "Google Chrome");
  } catch (error) {
    const message = String(error?.message || error);
    if (action === "browser.media_volume" && /JavaScript from Apple Events|Apple Events/i.test(message)) {
      try {
        return { action, ...(await adjustYouTubeVolumeWithKeyboard(input)) };
      } catch (fallbackError) {
        const fallbackMessage = String(fallbackError?.message || fallbackError);
        if (/assistive access|not allowed to send keystrokes|System Events/i.test(fallbackMessage)) {
          return { ok: false, action, message: "ยังควบคุมเสียง YouTube ไม่ได้ค่ะ กรุณาอนุญาต Accessibility ให้ NIVA ใน System Settings > Privacy & Security > Accessibility" };
        }
        return { ok: false, action, message: "ยังปรับเสียง YouTube ไม่สำเร็จค่ะ กรุณาเปิดแท็บเพลงแล้วลองใหม่อีกครั้ง" };
      }
    }
    if (/has no open window|can't get window|ไม่พบ.*window/i.test(message)) {
      return { ok: false, action, message: "ยังไม่มีหน้าต่าง Chrome หรือแท็บ YouTube ที่ควบคุมได้ค่ะ เปิดเพลงก่อนแล้วลองใหม่อีกครั้ง" };
    }
    if (/JavaScript from Apple Events|Apple Events/i.test(message)) {
      return { ok: false, action, message: "Chrome ยังไม่อนุญาตให้ NIVA ควบคุมตัวเล่นในหน้าเว็บค่ะ กรุณาเปิด Chrome > View > Developer > Allow JavaScript from Apple Events" };
    }
    return { ok: false, action, message: message || "ยังควบคุมเบราว์เซอร์ไม่ได้ค่ะ" };
  }
  if (raw === "__NIVA_NO_YOUTUBE_TAB__") {
    return { ok: false, action, message: "ยังไม่พบแท็บ YouTube ที่กำลังเล่นเพลงค่ะ เปิดเพลงก่อนแล้วลองใหม่อีกครั้ง" };
  }
  try {
    return { action, ...JSON.parse(raw) };
  } catch {
    return { ok: true, action, message: raw || "Browser action completed" };
  }
}

async function executeDesktopAction(payload) {
  const action = String(payload?.type || "");
  const input = payload?.input && typeof payload.input === "object" ? payload.input : {};
  const appName = String(input.app || "").trim();
  if (!appName || !["desktop.inspect_app", "desktop.open_app", "desktop.close_app"].includes(action)) {
    throw new Error("Unsupported desktop application action");
  }
  const installed = await isApplicationInstalled(appName);
  if (action === "desktop.inspect_app") {
    return { ok: true, action, app: appName, installed, message: installed ? `พบ ${appName} ในเครื่อง` : `ไม่พบ ${appName} ในเครื่อง` };
  }
  const verb = action === "desktop.open_app" ? "เปิด" : "ปิด";
  if (!installed) {
    const downloadUrl = officialApplicationDownloads[appName] || "";
    const message = downloadUrl
      ? `ยังไม่พบ ${appName} ในเครื่องค่ะ ดาวน์โหลดได้จาก ${downloadUrl}`
      : `ยังไม่พบ ${appName} ในเครื่องค่ะ กรุณาติดตั้งโปรแกรมก่อนแล้วลองอีกครั้ง`;
    return { ok: false, action, app: appName, installed: false, downloadUrl, message };
  }
  const options = {
    type: "question",
    title: `${verb}โปรแกรมด้วย NIVA?`,
    message: `${verb} ${appName} หรือไม่?`,
    detail: input.spokenApp && input.spokenApp !== appName ? `ได้ยินชื่อว่า “${input.spokenApp}” และจับคู่เป็น “${appName}”` : "",
    buttons: ["ยกเลิก", verb],
    defaultId: 1,
    cancelId: 0,
    noLink: true,
  };
  const confirmation = mainWindow && !mainWindow.isDestroyed()
    ? await dialog.showMessageBox(mainWindow, options)
    : await dialog.showMessageBox(options);
  if (confirmation.response !== 1) return { ok: false, cancelled: true, action, message: "ผู้ใช้ยกเลิก" };
  if (browserRunContext.getStore()?.cancelled) throw new Error("Desktop run cancelled while awaiting approval");
  if (action === "desktop.open_app") {
    await runNativeCommand("open", ["-a", appName]);
  } else {
    await runAppleScript(`tell application ${JSON.stringify(appName)} to quit`);
  }
  return { ok: true, action, app: appName, message: `${verb} ${appName} แล้ว` };
}

const officialApplicationDownloads = {
  "Visual Studio Code": "https://code.visualstudio.com/download",
  "Google Chrome": "https://www.google.com/chrome/",
  Firefox: "https://www.mozilla.org/firefox/new/",
  Arc: "https://arc.net/download",
  Discord: "https://discord.com/download",
  LINE: "https://line.me/en/download",
  Slack: "https://slack.com/downloads/mac",
  "zoom.us": "https://zoom.us/download",
  Spotify: "https://www.spotify.com/download/",
  Notion: "https://www.notion.com/desktop",
  Postman: "https://www.postman.com/downloads/",
  Docker: "https://www.docker.com/products/docker-desktop/",
  "GitHub Desktop": "https://desktop.github.com/download/",
  "Microsoft Excel": "https://www.microsoft.com/microsoft-365/download-office",
  "Microsoft Word": "https://www.microsoft.com/microsoft-365/download-office",
  "Microsoft PowerPoint": "https://www.microsoft.com/microsoft-365/download-office",
};

async function isApplicationInstalled(appName) {
  const knownPaths = appName === "Visual Studio Code"
    ? [
        "/Applications/Visual Studio Code.app",
        path.join(app.getPath("home"), "Applications", "Visual Studio Code.app"),
      ]
    : [];
  if (knownPaths.some((candidate) => fs.existsSync(candidate))) return true;

  return new Promise((resolve) => {
    execFile("open", ["-Ra", appName], (error) => resolve(!error));
  });
}

function remindersPath() {
  return path.join(app.getPath("userData"), "niva-reminders.json");
}

function preferencesPath() {
  return path.join(app.getPath("userData"), "niva-preferences.json");
}

function biometricsPath() {
  return path.join(app.getPath("userData"), "niva-biometrics.bin");
}

function dailyPlansPath() {
  return path.join(app.getPath("userData"), "niva-daily-plans.json");
}

function readDailyPlans() {
  try {
    const parsed = JSON.parse(fs.readFileSync(dailyPlansPath(), "utf8"));
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeDailyPlans(plans) {
  fs.mkdirSync(path.dirname(dailyPlansPath()), { recursive: true });
  fs.writeFileSync(dailyPlansPath(), JSON.stringify(plans.slice(-500), null, 2));
}

function googleCalendarDate(value) {
  return new Date(value).toISOString().replace(/[-:]/g, "").replace(/\.\d{3}Z$/, "Z");
}

function createDailyPlan(payload) {
  const title = String(payload?.title || "").trim().slice(0, 200);
  const startAt = Number(payload?.startAt);
  const endAt = Number(payload?.endAt);
  if (!title || !Number.isFinite(startAt) || !Number.isFinite(endAt) || endAt <= startAt) {
    throw new Error("ข้อมูลแผนไม่ครบ ต้องมีชื่อ เวลาเริ่ม และเวลาจบ");
  }
  const plan = { id: `plan-${Date.now()}`, title, startAt, endAt, status: "planned", createdAt: Date.now() };
  const plans = readDailyPlans();
  plans.push(plan);
  writeDailyPlans(plans);
  const params = new URLSearchParams({
    action: "TEMPLATE",
    text: title,
    dates: `${googleCalendarDate(startAt)}/${googleCalendarDate(endAt)}`,
    details: "วางแผนโดย NIVA",
  });
  return { ...plan, calendarUrl: `https://calendar.google.com/calendar/render?${params.toString()}` };
}

function routineStatus() {
  const now = Date.now();
  const totals = { ...activityState.totals };
  if (activityState.appName && activityState.startedAt) {
    totals[activityState.appName] = (totals[activityState.appName] || 0) + now - activityState.startedAt;
  }
  return { dateKey: activityState.dateKey, currentApp: activityState.appName, currentSince: activityState.startedAt, totals };
}

function readBiometricProfiles() {
  try {
    const encrypted = fs.readFileSync(biometricsPath());
    if (!safeStorage.isEncryptionAvailable()) return [];
    const parsed = JSON.parse(safeStorage.decryptString(encrypted));
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeBiometricProfiles(profiles) {
  if (!safeStorage.isEncryptionAvailable()) throw new Error("Secure local storage is unavailable");
  fs.mkdirSync(path.dirname(biometricsPath()), { recursive: true });
  fs.writeFileSync(biometricsPath(), safeStorage.encryptString(JSON.stringify(profiles)));
}

function normalizeEmbedding(value) {
  const numbers = Array.isArray(value) ? value.map(Number).filter(Number.isFinite).slice(0, 2048) : [];
  const magnitude = Math.sqrt(numbers.reduce((sum, number) => sum + number * number, 0));
  if (numbers.length < 8 || magnitude === 0) throw new Error("Biometric template is invalid");
  return numbers.map((number) => number / magnitude);
}

function matchBiometric(kind, embedding) {
  const probe = normalizeEmbedding(embedding);
  const profiles = readBiometricProfiles().filter((profile) => profile.kind === kind && profile.embedding.length === probe.length);
  const matches = profiles.map((profile) => ({
    id: profile.id,
    name: profile.name,
    score: profile.embedding.reduce((sum, number, index) => sum + number * probe[index], 0),
  })).sort((a, b) => b.score - a.score);
  const best = matches[0] || null;
  const threshold = kind === "voice" ? 0.82 : 0.92;
  return { matched: Boolean(best && best.score >= threshold), enrolled: profiles.length > 0, threshold, best };
}

function enrollBiometric(payload) {
  const kind = payload?.kind === "voice" ? "voice" : "face";
  const name = String(payload?.name || "Owner").trim().slice(0, 80);
  // NIVA supports exactly one local voice owner. Re-enrollment replaces every
  // previous voice template while leaving face profiles untouched.
  const profiles = readBiometricProfiles().filter((profile) => (
    kind === "voice" ? profile.kind !== "voice" : !(profile.kind === kind && profile.name === name)
  ));
  const profile = { id: `${kind}-${Date.now()}`, kind, name, embedding: normalizeEmbedding(payload?.embedding), createdAt: new Date().toISOString() };
  profiles.push(profile);
  writeBiometricProfiles(profiles);
  return { id: profile.id, kind, name, createdAt: profile.createdAt };
}

function loadDesktopPreferences() {
  try {
    const value = JSON.parse(fs.readFileSync(preferencesPath(), "utf8"));
    doNotDisturbEnabled = Boolean(value.doNotDisturb);
    speechOutputMuted = Boolean(value.speechOutputMuted);
    environmentalState.enabled = value.environmentalAlertsEnabled !== false;
    environmentalState.location = sanitizeLocation(value.environmentalLocation) || environmentalState.location;
    environmentalState.locationLabel = String(value.environmentalLocationLabel || environmentalState.locationLabel).slice(0, 160);
    environmentalState.rainAlertActive = Boolean(value.environmentalRainAlertActive);
    environmentalState.lastForecastAnnouncedAt = Number(value.environmentalLastForecastAnnouncedAt || 0);
    socialNotificationsEnabled = value.socialNotificationsEnabled !== false;
  } catch {
    doNotDisturbEnabled = false;
  }
}

function saveDesktopPreferences() {
  fs.mkdirSync(path.dirname(preferencesPath()), { recursive: true });
  fs.writeFileSync(preferencesPath(), JSON.stringify({
    doNotDisturb: doNotDisturbEnabled,
    speechOutputMuted,
    environmentalAlertsEnabled: environmentalState.enabled,
    environmentalLocation: environmentalState.location,
    environmentalLocationLabel: environmentalState.locationLabel,
    environmentalRainAlertActive: environmentalState.rainAlertActive,
    environmentalLastForecastAnnouncedAt: environmentalState.lastForecastAnnouncedAt,
    socialNotificationsEnabled,
  }, null, 2));
}

function sanitizeLocation(value) {
  const latitude = Number(value?.latitude);
  const longitude = Number(value?.longitude);
  const accuracy = Number(value?.accuracy);
  if (!Number.isFinite(latitude) || latitude < -90 || latitude > 90) return null;
  if (!Number.isFinite(longitude) || longitude < -180 || longitude > 180) return null;
  return {
    latitude: Math.round(latitude * 10_000) / 10_000,
    longitude: Math.round(longitude * 10_000) / 10_000,
    accuracy: Number.isFinite(accuracy) ? Math.round(accuracy) : null,
  };
}

function setDoNotDisturb(enabled) {
  doNotDisturbEnabled = Boolean(enabled);
  saveDesktopPreferences();
  updateTrayMenu();
  emitToRenderer("niva:dnd-changed", doNotDisturbEnabled);
  return { enabled: doNotDisturbEnabled };
}

function readReminders() {
  try {
    const parsed = JSON.parse(fs.readFileSync(remindersPath(), "utf8"));
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeReminders(reminders) {
  const target = remindersPath();
  fs.mkdirSync(path.dirname(target), { recursive: true });
  fs.writeFileSync(target, JSON.stringify(reminders, null, 2));
}

function emitToRenderer(channel, payload) {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send(channel, payload);
    return true;
  }
  return false;
}

function beginSpeechActivity(message = "") {
  nativeSpeechActivityCount += 1;
  emitToRenderer("niva:speech-state", { speaking: true, text: String(message || "") });
}

function endSpeechActivity(message = "") {
  nativeSpeechActivityCount = Math.max(0, nativeSpeechActivityCount - 1);
  if (nativeSpeechActivityCount === 0) emitToRenderer("niva:speech-state", { speaking: false, text: String(message || "") });
}

function splitSpeechByLanguage(message) {
  const tokens = String(message).match(/[\u0E00-\u0E7F]+|[A-Za-z][A-Za-z0-9'._+-]*(?:\s+[A-Za-z][A-Za-z0-9'._+-]*)*|\d+(?:[.,:]\d+)*|[^A-Za-z\d\u0E00-\u0E7F]+/g) || [];
  const segments = [];
  for (const token of tokens) {
    const hasThai = /[\u0E00-\u0E7F]/.test(token);
    const hasEnglish = /[A-Za-z]/.test(token);
    const previous = segments[segments.length - 1];
    const language = hasThai ? "th" : hasEnglish ? "en" : previous?.language || "th";
    if (previous?.language === language) previous.text += token;
    else segments.push({ language, text: token });
  }
  return segments
    .filter((segment) => segment.text.trim())
    .map((segment) => ({ ...segment, text: segment.text.replace(/\s+/g, " ").trim() }));
}

const THAI_MONTH_SPEECH = {
  "ม.ค.": "มกราคม", "ก.พ.": "กุมภาพันธ์", "มี.ค.": "มีนาคม", "เม.ย.": "เมษายน",
  "พ.ค.": "พฤษภาคม", "มิ.ย.": "มิถุนายน", "ก.ค.": "กรกฎาคม", "ส.ค.": "สิงหาคม",
  "ก.ย.": "กันยายน", "ต.ค.": "ตุลาคม", "พ.ย.": "พฤศจิกายน", "ธ.ค.": "ธันวาคม",
};

function naturalizeSpeechText(text) {
  let result = String(text || "");
  result = result.replace(/(^|[^\d])5{2,}(?!\d)/g, (match, prefix) => {
    const count = match.slice(prefix.length).length;
    return `${prefix}${Array.from({ length: count }, () => "ห้า").join(" ")}`;
  });
  const monthPattern = Object.keys(THAI_MONTH_SPEECH)
    .map((month) => month.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"))
    .join("|");
  result = result.replace(new RegExp(`(\\d{1,2})\\s*(${monthPattern})(?:\\s*(\\d{4}))?`, "g"), (_match, day, month, year) => {
    const spokenYear = year ? ` พ.ศ. ${year}` : "";
    return `วันที่ ${day} ${THAI_MONTH_SPEECH[month]}${spokenYear}`;
  });
  result = result.replace(/(?:เวลา\s*)?(\d{1,2}):(\d{2})(?:\s*น\.)?/g, (_match, hour, minute) => {
    return Number(minute) === 0 ? `เวลา ${Number(hour)} นาฬิกา` : `เวลา ${Number(hour)} นาฬิกา ${Number(minute)} นาที`;
  });
  return result;
}

function compactSpeechText(text) {
  return naturalizeSpeechText(text)
    .replace(/https?:\/\/\S+/gi, "")
    .replace(/[⭐🌟😊🙂🤔]+/gu, "")
    .replace(/\s+/g, " ")
    .replace(/([.!?])\1+/g, "$1")
    .trim();
}

function runNativeSpeechSegment(segment, options) {
  const voice = segment.language === "en"
    ? String(options.englishVoice || "Samantha")
    : String(options.thaiVoice || options.voice || "Kanya");
  const requestedRate = Number(options.rate || 168);
  const rate = segment.language === "en"
    ? Math.max(165, Math.min(195, requestedRate + 10))
    : Math.max(158, Math.min(178, requestedRate));
  const spokenText = segment.text
    .replace(/\s+([,.!?;:])/g, "$1")
    .replace(/([,.!?;:])(?=\S)/g, "$1 ")
    .trim();
  const speechProcess = spawn("say", ["-v", voice, "-r", String(rate), spokenText], { stdio: "ignore" });
  nativeSpeechProcess = speechProcess;
  return new Promise((resolve, reject) => {
    speechProcess.once("error", reject);
    speechProcess.once("exit", (code, signal) => resolve({ interrupted: signal !== null || code !== 0 }));
  });
}

async function speak(text, options = {}) {
  const message = compactSpeechText(text);
  if (!message) return Promise.resolve({ ok: false, skipped: true });
  if (speechOutputMuted) {
    writeVoiceDiagnostic({ stage: "tts.skipped", detail: "Speech output is muted" });
    return Promise.resolve({ ok: false, skipped: true, muted: true });
  }
  if (doNotDisturbEnabled && !options.critical) {
    writeVoiceDiagnostic({ stage: "tts.skipped", detail: "Do Not Disturb is enabled" });
    return Promise.resolve({ ok: false, skipped: true });
  }
  writeVoiceDiagnostic({ stage: "tts.requested", detail: message });
  if (options.notify !== false) new Notification({ title: options.title || "NIVA", body: message }).show();
  if (process.platform === "darwin") {
    if (options.interrupt && protectedSocialSpeechPending === 0) {
      nativeSpeechGeneration += 1;
      if (nativeSpeechProcess) nativeSpeechProcess.kill();
    }
    const generation = nativeSpeechGeneration;
    beginSpeechActivity(message);
    const queuedSpeech = async () => {
      try {
        if (generation !== nativeSpeechGeneration) return { ok: false, skipped: true };
        for (const segment of splitSpeechByLanguage(message)) {
          if (generation !== nativeSpeechGeneration) return { ok: false, skipped: true };
          const result = await runNativeSpeechSegment(segment, options);
          if (result.interrupted) {
            writeVoiceDiagnostic({ stage: "tts.interrupted", detail: message });
            nativeSpeechProcess = null;
            return { ok: false, interrupted: true };
          }
        }
        writeVoiceDiagnostic({ stage: "tts.finished", detail: message });
        nativeSpeechProcess = null;
        return { ok: true, interrupted: false };
      } catch (error) {
        writeVoiceDiagnostic({ stage: "tts.error", detail: error.message });
        nativeSpeechProcess = null;
        throw error;
      } finally {
        endSpeechActivity(message);
      }
    };
    nativeSpeechQueue = nativeSpeechQueue.catch(() => ({ ok: false })).then(queuedSpeech);
    return nativeSpeechQueue;
  }
  emitToRenderer("niva:speak", { text: message, interrupt: Boolean(options.interrupt) });
  return Promise.resolve({ ok: true, delegated: true });
}

function setSpeechOutputMuted(muted) {
  speechOutputMuted = Boolean(muted);
  if (speechOutputMuted) stopSpeaking();
  saveDesktopPreferences();
  return { muted: speechOutputMuted };
}

function stopSpeaking() {
  nativeSpeechGeneration += 1;
  if (nativeSpeechProcess) {
    nativeSpeechProcess.kill();
    nativeSpeechProcess = null;
  }
  emitToRenderer("niva:stop-speak", {});
  nativeSpeechActivityCount = 0;
  emitToRenderer("niva:speech-state", { speaking: false });
  writeVoiceDiagnostic({ stage: "tts.stopped", detail: "Stopped by user" });
  return { ok: true };
}

function readBatteryState() {
  return new Promise((resolve) => {
    if (process.platform !== "darwin") {
      resolve({ available: false, percent: null, charging: false });
      return;
    }
    execFile("pmset", ["-g", "batt"], (error, stdout) => {
      if (error) {
        resolve({ available: false, percent: null, charging: false });
        return;
      }
      const percent = Number(stdout.match(/(\d+)%/)?.[1]);
      const charging = /AC Power|charging|charged/i.test(stdout) && !/discharging/i.test(stdout);
      resolve({ available: Number.isFinite(percent), percent: Number.isFinite(percent) ? percent : null, charging });
    });
  });
}

function execFileText(command, args, options = {}) {
  return new Promise((resolve, reject) => {
    execFile(command, args, { timeout: 15_000, maxBuffer: 4 * 1024 * 1024, ...options }, (error, stdout, stderr) => {
      if (error) {
        reject(new Error(String(stderr || error.message).trim()));
        return;
      }
      resolve(String(stdout || stderr || "").trim());
    });
  });
}

async function readMachineDetails() {
  if (process.platform !== "darwin") return null;
  try {
    const output = await execFileText("/usr/sbin/system_profiler", ["SPHardwareDataType", "SPSoftwareDataType", "-json"]);
    const payload = JSON.parse(output);
    const hardware = payload?.SPHardwareDataType?.[0] || {};
    const software = payload?.SPSoftwareDataType?.[0] || {};
    const coreMatch = String(hardware.number_processors || "").match(/proc\s+(\d+):(\d+):(\d+)/i);
    return {
      modelName: String(hardware.machine_name || "Mac"),
      modelIdentifier: String(hardware.machine_model || ""),
      chip: String(hardware.chip_type || ""),
      memory: String(hardware.physical_memory || ""),
      totalCores: coreMatch ? Number(coreMatch[1]) : null,
      performanceCores: coreMatch ? Number(coreMatch[2]) : null,
      efficiencyCores: coreMatch ? Number(coreMatch[3]) : null,
      macOS: String(software.os_version || "").replace(/\s*\([^)]*\)\s*$/, ""),
    };
  } catch {
    return null;
  }
}

function readMacmonSample(command) {
  return new Promise((resolve, reject) => {
    const child = spawn(command, ["--interval", "250", "pipe"], { stdio: ["ignore", "pipe", "pipe"] });
    let output = "";
    let errors = "";
    const timer = setTimeout(() => {
      child.kill("SIGTERM");
      reject(new Error(errors.trim() || "macmon did not return a sample in time"));
    }, 5_000);
    const finish = () => {
      const parsed = parseMacmonTemperature(output);
      if (!parsed) return false;
      clearTimeout(timer);
      child.kill("SIGTERM");
      resolve(parsed);
      return true;
    };
    child.stdout.on("data", (chunk) => {
      output += String(chunk);
      finish();
    });
    child.stderr.on("data", (chunk) => { errors += String(chunk); });
    child.once("error", (error) => {
      clearTimeout(timer);
      reject(error);
    });
    child.once("exit", () => {
      clearTimeout(timer);
      const parsed = parseMacmonTemperature(output);
      if (parsed) resolve(parsed);
      else reject(new Error(errors.trim() || "macmon returned no temperature sample"));
    });
  });
}

async function readSystemTemperature() {
  const machine = await readMachineDetails();
  if (process.platform !== "darwin") {
    return { available: false, machine, error: "รองรับการอ่านอุณหภูมิเครื่องบน macOS เท่านั้นในตอนนี้" };
  }

  const macmonCandidates = ["/opt/homebrew/bin/macmon", "/usr/local/bin/macmon"];
  for (const helper of macmonCandidates) {
    if (!fs.existsSync(helper)) continue;
    try {
      const parsed = await readMacmonSample(helper);
      const hottest = Math.max(...parsed.sensors.map((sensor) => sensor.celsius));
      return {
        available: true,
        ...parsed,
        machine,
        assessment: assessTemperature(parsed.cpuCelsius ?? hottest),
        source: "macmon",
      };
    } catch {
      // Fall through to the next available sensor provider.
    }
  }

  const helperCandidates = [
    "/opt/homebrew/bin/osx-cpu-temp",
    "/usr/local/bin/osx-cpu-temp",
  ];
  for (const helper of helperCandidates) {
    if (!fs.existsSync(helper)) continue;
    try {
      const output = await execFileText(helper, []);
      const celsius = Number(output.match(/(-?\d+(?:\.\d+)?)\s*(?:°?C)?/i)?.[1]);
      if (Number.isFinite(celsius)) {
        return {
          available: true,
          machine,
          cpuCelsius: celsius,
          gpuCelsius: null,
          batteryCelsius: null,
          sensors: [{ name: "CPU temperature", celsius }],
          thermalPressure: null,
          assessment: assessTemperature(celsius),
          source: "osx-cpu-temp",
        };
      }
    } catch {
      // Fall through to the macOS built-in sensor reader.
    }
  }

  try {
    const command = "/usr/bin/powermetrics --samplers all -n 1 -i 500 2>&1";
    const output = await runAppleScript(`do shell script ${JSON.stringify(command)} with administrator privileges`);
    const parsed = parsePowermetricsTemperature(output);
    const hottest = parsed.sensors.reduce((maximum, sensor) => Math.max(maximum, sensor.celsius), Number.NEGATIVE_INFINITY);
    const representative = parsed.cpuCelsius ?? (Number.isFinite(hottest) ? hottest : null);
    const available = parsed.sensors.length > 0 || Boolean(parsed.thermalPressure);
    return {
      available,
      machine,
      ...parsed,
      assessment: assessTemperature(representative),
      source: "powermetrics",
      error: available ? undefined : "macOS รุ่นนี้ไม่เปิดค่าอุณหภูมิเป็นองศาจากเซนเซอร์ระบบ",
    };
  } catch (error) {
    const message = error instanceof Error ? error.message : String(error);
    const cancelled = /User canceled|cancelled|ยกเลิก/i.test(message);
    return {
      available: false,
      machine,
      permissionRequired: true,
      error: cancelled
        ? "ยกเลิกการอนุญาตอ่านเซนเซอร์ จึงยังบอกอุณหภูมิจริงไม่ได้"
        : `อ่านเซนเซอร์ไม่สำเร็จ: ${message}`,
    };
  }
}

async function pollBattery() {
  const state = await readBatteryState();
  emitToRenderer("niva:battery", state);
  if (!state.available) return;

  const wasCharging = Boolean(previousBatteryState?.charging);
  if (state.charging && !wasCharging) {
    fullChargeNagSuppressed = false;
    lastFullChargeNagAt = 0;
    fullChargeNagCount = 0;
    speak(`ไอซ์เสียบชาร์จแล้วค่ะ ตอนนี้แบต ${state.percent} เปอร์เซ็นต์`, { title: "NIVA Battery", critical: true });
  }

  if (state.charging && state.percent >= 100 && !fullChargeNagSuppressed) {
    const now = Date.now();
    if (now - lastFullChargeNagAt >= 60_000) {
      lastFullChargeNagAt = now;
      const reminders = [
        "ชาร์จเสร็จแล้วค่ะ แบตเต็ม 100 เปอร์เซ็นต์ ถอดสายชาร์จได้แล้วไอซ์",
        "ไอซ์ แบตเต็มแล้ว ถอดสายชาร์จได้แล้วค่ะ อย่าปล่อยเสียบทิ้งไว้นาน",
        "แบตเต็มเรียบร้อยแล้วค่ะ ถึงเวลาปลดสายชาร์จแล้วนะคะ",
        "แจ้งเตือนอีกรอบค่ะ ตอนนี้แบต 100 เปอร์เซ็นต์แล้ว ถอดปลั๊กได้เลย",
        "ไอซ์คะ เครื่องชาร์จเต็มมาสักพักแล้ว ช่วยถอดสายให้หน่อยค่ะ",
        "ภารกิจชาร์จแบตเสร็จสมบูรณ์แล้วค่ะ เหลือภารกิจถอดสายของไอซ์นะคะ",
        "แบตไม่รับเพิ่มแล้วค่ะ เต็ม 100 เปอร์เซ็นต์ ถอดสายได้แล้ว",
        "นีว่ามาเตือนอีกครั้งนะคะ แบตเต็มแล้ว อย่าลืมปลดสายชาร์จ",
        "ไอซ์ แบตเต็มจนไม่มีที่ให้ไฟเข้าแล้วค่ะ ถอดสายเสียทีนะคะ",
        "ยังเสียบสายอยู่เหรอคะ แบตเต็มแล้วนะ ถอดออกได้แล้วค่ะ",
        "เตือนรอบนี้แบบจริงจังค่ะ แบตเต็มแล้ว กรุณาถอดสายชาร์จด้วย",
        "ไอซ์ อย่าทำเป็นไม่ได้ยินค่ะ แบต 100 เปอร์เซ็นต์แล้ว ถอดสายได้แล้ว",
        "แบตเต็มแล้วโว้ยไอซ์ ถอดสายชาร์จสักที จะเสียบคาไว้ทำไมเนี่ย",
        "สายชาร์จยังไม่หลุดอีกเหรอไอซ์ แบตเต็มจนจะตั้งรกรากแล้วนะ",
        "ไอซ์ ถอดสายชาร์จได้แล้ว แม่งเต็ม 100 เปอร์เซ็นต์มาหลายรอบแล้ว",
        "จะให้นีว่าเตือนจนเสียงแหบเลยใช่ไหมไอซ์ ถอดสายชาร์จเดี๋ยวนี้",
        "แบตเต็มแล้วไอซ์ ปล่อยสายได้แล้ว อย่าดื้อกับเรื่องง่าย ๆ สิวะ",
        "เตือนอีกแล้วนะไอซ์ ถอดสายชาร์จสักที ก่อนนีว่าจะบ่นยาวกว่านี้",
      ];
      const message = reminders[fullChargeNagCount % reminders.length];
      fullChargeNagCount += 1;
      speak(message, { title: "NIVA Battery Full", interrupt: false, critical: true });
    }
  }

  if (!state.charging && wasCharging) {
    fullChargeNagSuppressed = false;
    lastFullChargeNagAt = 0;
    fullChargeNagCount = 0;
  }
  previousBatteryState = state;

  if (state.charging) {
    batteryAlertLevel = null;
    lastBatteryPromptLevel = null;
    return;
  }
  const level = state.percent <= 5 ? 5 : state.percent <= 10 ? 10 : state.percent <= 20 ? 20 : state.percent <= 50 ? 50 : null;
  if (level === null || batteryAlertLevel === level) return;
  batteryAlertLevel = level;
  const shouldAutoSave = level <= 20;
  const message = level === 50
    ? `แบตเตอรี่เหลือ ${state.percent} เปอร์เซ็นต์ค่ะ ควรเตรียมเสียบชาร์จนะคะ`
    : `แบตเตอรี่เหลือ ${state.percent} เปอร์เซ็นต์ค่ะ ควรเสียบชาร์จ นีว่ากำลังเปิดโหมดประหยัดพลังงานให้ค่ะ`;
  speak(message, { title: "NIVA Battery", interrupt: false, critical: level <= 10 });
  if (shouldAutoSave) {
    const result = await setLowPowerMode(true);
    emitToRenderer("niva:low-power-auto", { ...state, level, result });
  }
  if (!shouldAutoSave && lastBatteryPromptLevel !== level) {
    lastBatteryPromptLevel = level;
    emitToRenderer("niva:battery-action", { ...state, level, message });
  }
}

function suppressFullChargeNag() {
  fullChargeNagSuppressed = true;
  lastFullChargeNagAt = 0;
  return { ok: true, suppressed: true };
}

function setLowPowerMode(enabled) {
  return new Promise((resolve) => {
    if (process.platform !== "darwin") return resolve({ ok: false, error: "Low Power Mode control is available on macOS only" });
    const value = enabled ? "1" : "0";
    const command = `/usr/bin/pmset -b lowpowermode ${value}`;
    const script = `do shell script ${JSON.stringify(command)} with administrator privileges`;
    execFile("osascript", ["-e", script], (error) => {
      if (error) return resolve({ ok: false, error: error.message });
      resolve({ ok: true, enabled: Boolean(enabled) });
    });
  });
}

function readSocialNotifications() {
  return new Promise((resolve) => {
    if (process.platform !== "darwin") return resolve([]);
    const script = [
      'tell application "System Events"',
      'if not (exists process "NotificationCenter") then return ""',
      'tell process "NotificationCenter"',
      'set rows to {}',
      'try',
      'repeat with itemText in (value of every static text of entire contents)',
      'set cleanText to itemText as text',
      'if cleanText is not "" then set end of rows to cleanText',
      'end repeat',
      'end try',
      "set AppleScript's text item delimiters to linefeed",
      'return rows as text',
      'end tell',
      'end tell',
    ].join("\n");
    execFile("osascript", ["-e", script], (error, stdout) => {
      if (error) {
        writeVoiceDiagnostic({ stage: "social_notifications.unavailable", detail: error.message });
        if (!socialPermissionWarningShown) {
          socialPermissionWarningShown = true;
          new Notification({
            title: "อนุญาตให้ NIVA อ่านแจ้งเตือน",
            body: "เปิด System Settings > Privacy & Security > Accessibility แล้วเปิดสิทธิ์ให้ Electron หรือ NIVA จากนั้นปิดและเปิด NIVA ใหม่",
          }).show();
        }
        return resolve([]);
      }
      const lines = String(stdout || "").split(/\r?\n/).map((line) => line.trim()).filter(Boolean);
      resolve(lines);
    });
  });
}

async function pollSocialNotifications() {
  if (!socialNotificationsEnabled) return;
  const lines = await readSocialNotifications();
  const observedAt = new Date();
  for (const { appName, sender, text } of parseInstagramNotifications(lines)) {
    const signature = `${appName}|${sender}|${text}`;
    if (seenSocialNotifications.has(signature)) continue;
    seenSocialNotifications.add(signature);
    if (seenSocialNotifications.size > 100) seenSocialNotifications.delete(seenSocialNotifications.values().next().value);
    const time = observedAt.toLocaleTimeString("th-TH", { hour: "2-digit", minute: "2-digit" });
    const payload = { appName, sender, text, time, observedAt: observedAt.toISOString() };
    emitToRenderer("niva:social-notification", payload);
    void queueSocialAnnouncement(payload);
  }
}

async function queueSocialAnnouncement({ appName, sender, text }) {
  protectedSocialSpeechPending += 1;
  try {
    await speak(`มี ${appName} แจ้งเตือนจาก ${sender} ข้อความว่า ${text}`, {
      title: `${appName} · ${sender}`,
      notify: false,
    });
  } finally {
    protectedSocialSpeechPending = Math.max(0, protectedSocialSpeechPending - 1);
  }
}

function pollReminders() {
  const now = Date.now();
  const reminders = readReminders();
  let changed = false;
  for (const reminder of reminders) {
    if (reminder.status !== "pending" || Number(reminder.dueAt) > now) continue;
    reminder.status = "completed";
    reminder.completedAt = new Date(now).toISOString();
    const scheduledTime = new Intl.DateTimeFormat("th-TH", {
      timeZone: "Asia/Bangkok",
      hour: "2-digit",
      minute: "2-digit",
      hourCycle: "h23",
    }).format(new Date(Number(reminder.dueAt)));
    reminder.announcement = `ตอนนี้ถึงเวลา ${scheduledTime} น. ตามที่ตั้งแจ้งเตือนไว้แล้วค่ะ ${reminder.message}`;
    changed = true;
    speak(reminder.announcement, { title: `NIVA Reminder · ${scheduledTime} น.`, interrupt: false });
    emitToRenderer("niva:reminder-fired", reminder);
  }
  if (changed) writeReminders(reminders);
}

function createReminder(payload) {
  const message = String(payload?.message || "").trim();
  const dueAt = Number(payload?.dueAt);
  if (!message || !Number.isFinite(dueAt) || dueAt <= Date.now()) throw new Error("Reminder needs a future time and message");
  const reminders = readReminders();
  const reminder = { id: `reminder-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`, message, dueAt, status: "pending", createdAt: new Date().toISOString() };
  reminders.push(reminder);
  writeReminders(reminders);
  return reminder;
}

function thaiDateTime(timestamp) {
  return new Intl.DateTimeFormat("th-TH", {
    timeZone: "Asia/Bangkok", day: "numeric", month: "short",
    hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(new Date(timestamp));
}

function thaiForecastTime(timestamp) {
  const target = new Date(timestamp);
  const now = new Date();
  const sameBangkokDay = new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Bangkok" }).format(target)
    === new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Bangkok" }).format(now);
  const time = new Intl.DateTimeFormat("th-TH", {
    timeZone: "Asia/Bangkok", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(target);
  return sameBangkokDay ? `วันนี้ประมาณ ${time} น.` : `ประมาณ ${thaiDateTime(timestamp)}`;
}

function friendlyWeatherLocation(label) {
  const value = String(label || "").trim();
  if (!value || value === "ตำแหน่งปัจจุบัน") return "บริเวณนี้";
  if (/bangkok/i.test(value) || /กรุงเทพ/i.test(value)) return "กรุงเทพฯ";
  return value.split(",")[0].trim().slice(0, 60) || "บริเวณนี้";
}

function haversineKm(origin, destination) {
  const rad = (degrees) => degrees * Math.PI / 180;
  const lat1 = rad(origin.latitude);
  const lat2 = rad(destination.latitude);
  const deltaLat = lat2 - lat1;
  const deltaLon = rad(destination.longitude - origin.longitude);
  const a = Math.sin(deltaLat / 2) ** 2 + Math.cos(lat1) * Math.cos(lat2) * Math.sin(deltaLon / 2) ** 2;
  return 6371 * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
}

async function reverseGeocodeLocation(location) {
  const key = readProjectEnv("GOOGLE_MAPS_API_KEY");
  if (!key) return "ตำแหน่งปัจจุบัน";
  try {
    const params = new URLSearchParams({ latlng: `${location.latitude},${location.longitude}`, language: "th", key });
    const response = await fetch(`https://maps.googleapis.com/maps/api/geocode/json?${params}`);
    if (!response.ok) return "ตำแหน่งปัจจุบัน";
    const payload = await response.json();
    return String(payload.results?.[0]?.formatted_address || "ตำแหน่งปัจจุบัน").slice(0, 160);
  } catch {
    return "ตำแหน่งปัจจุบัน";
  }
}

async function approximateNetworkLocation() {
  const response = await fetch("https://ipwho.is/", {
    headers: { accept: "application/json" },
    signal: AbortSignal.timeout(8_000),
  });
  if (!response.ok) throw new Error(`บริการตำแหน่งโดยประมาณตอบกลับ ${response.status}`);
  const payload = await response.json();
  const location = sanitizeLocation({
    latitude: payload.latitude,
    longitude: payload.longitude,
    accuracy: 25_000,
  });
  if (!payload.success || !location) throw new Error("บริการตำแหน่งโดยประมาณไม่ส่งพิกัดกลับมา");
  return {
    ...location,
    approximate: true,
    networkLabel: [payload.city, payload.region, payload.country].filter(Boolean).join(", ").slice(0, 160),
  };
}

async function fetchWindyForecast(location) {
  const key = readProjectEnv("WINDY_POINT_FORECAST_API_KEY") || readProjectEnv("WINDY_API_KEY");
  if (!key) throw new Error("ยังไม่ได้ตั้งค่า WINDY_POINT_FORECAST_API_KEY ใน backend/.env");
  const response = await fetch("https://api.windy.com/api/point-forecast/v2", {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify({
      lat: location.latitude, lon: location.longitude, model: "icon",
      parameters: [
        "temp", "dewpoint", "rh", "pressure", "precip", "convPrecip", "wind", "windGust",
        "ptype", "cape", "lclouds", "mclouds", "hclouds", "weatherWarnings",
      ],
      levels: ["surface", "850h", "700h", "500h"], key,
    }),
  });
  if (!response.ok) throw new Error(`Windy API ตอบกลับ ${response.status}`);
  return response.json();
}

function summarizeWindyForecast(payload, locationLabel) {
  const timestamps = Array.isArray(payload?.ts) ? payload.ts : [];
  const precipitation = payload?.["past3hprecip-surface"] || [];
  const temperatures = payload?.["temp-surface"] || [];
  const humidity = payload?.["rh-surface"] || [];
  const pressure = payload?.["pressure-surface"] || [];
  const gusts = payload?.["gust-surface"] || [];
  const cape = payload?.["cape-surface"] || [];
  const precipitationTypes = payload?.["ptype-surface"] || [];
  const lowClouds = payload?.["lclouds-surface"] || [];
  const mediumClouds = payload?.["mclouds-surface"] || [];
  const highClouds = payload?.["hclouds-surface"] || [];
  const warnings = payload?.["weatherwarnings-surface"] || [];
  const now = Date.now();
  const horizon = now + 24 * 60 * 60 * 1000;
  let firstRain = null;
  let peakRain = 0;
  let peakGust = 0;
  let peakCape = 0;
  let severeCode = null;
  let currentIndex = -1;
  const horizonTemperatures = [];
  timestamps.forEach((timestamp, index) => {
    if (timestamp < now || timestamp > horizon) return;
    if (currentIndex < 0 || Math.abs(timestamp - now) < Math.abs(timestamps[currentIndex] - now)) currentIndex = index;
    const rain = Number(precipitation[index] || 0);
    const gust = Number(gusts[index] || 0);
    const instability = Number(cape[index] || 0);
    const warning = Number(warnings[index] || 0);
    const precipitationType = Number(precipitationTypes[index] || 0);
    if (!firstRain && (rain >= 0.2 || precipitationType === 1)) firstRain = { timestamp, amount: rain };
    peakRain = Math.max(peakRain, rain);
    peakGust = Math.max(peakGust, gust);
    peakCape = Math.max(peakCape, instability);
    const temperature = Number(temperatures[index]);
    if (Number.isFinite(temperature)) horizonTemperatures.push(temperature > 150 ? temperature - 273.15 : temperature);
    if (warning >= 80) severeCode = Math.max(severeCode || 0, warning);
  });
  const currentTemperatureRaw = Number(temperatures[currentIndex]);
  const currentTemperature = Number.isFinite(currentTemperatureRaw)
    ? currentTemperatureRaw > 150 ? currentTemperatureRaw - 273.15 : currentTemperatureRaw
    : null;
  const currentHumidity = Number.isFinite(Number(humidity[currentIndex])) ? Number(humidity[currentIndex]) : null;
  const currentPressureRaw = Number(pressure[currentIndex]);
  const currentPressure = Number.isFinite(currentPressureRaw)
    ? currentPressureRaw > 2_000 ? currentPressureRaw / 100 : currentPressureRaw
    : null;
  const currentClouds = Math.max(
    Number(lowClouds[currentIndex] || 0), Number(mediumClouds[currentIndex] || 0), Number(highClouds[currentIndex] || 0),
  );
  const cloudMotion = cloudMotionFromWind(payload, currentIndex);
  const minTemperature = horizonTemperatures.length ? Math.min(...horizonTemperatures) : null;
  const maxTemperature = horizonTemperatures.length ? Math.max(...horizonTemperatures) : null;
  const hasSevereRainWarning = severeCode >= 80;
  const rainStrength = peakRain >= 7 ? "ค่อนข้างหนัก" : peakRain >= 2 ? "ปานกลาง" : "เล็กน้อย";
  const forecastStepMinutes = timestamps.length > 1
    ? Math.round(Math.abs(Number(timestamps[1]) - Number(timestamps[0])) / 60_000)
    : null;
  const rainText = firstRain
    ? `แบบจำลองคาดว่าฝนจะเริ่ม${thaiForecastTime(firstRain.timestamp)} ระดับ${rainStrength}${forecastStepMinutes ? ` โดยข้อมูลแบ่งเป็นช่วง ${forecastStepMinutes} นาที` : ""}`
    : hasSevereRainWarning
      ? "วันนี้มีความเสี่ยงฝน แต่เวลาเริ่มยังไม่ชัดเจน"
      : "วันนี้ยังไม่เห็นสัญญาณฝนชัดเจน";
  const risks = [];
  if (peakGust >= 17) risks.push(`ลมกระโชกสูงสุดประมาณ ${(peakGust * 3.6).toFixed(0)} กิโลเมตรต่อชั่วโมง`);
  if (severeCode >= 95) risks.push("มีสัญญาณพายุฝนฟ้าคะนอง");
  else if (severeCode >= 80) risks.push("มีสัญญาณฝนตกหนักหรือฝนซู่");
  else if (peakCape >= 1_500) risks.push("บรรยากาศไม่เสถียร มีโอกาสเกิดฝนฟ้าคะนอง");
  const conditions = [];
  if (currentTemperature !== null) conditions.push(`${currentTemperature.toFixed(0)} องศา`);
  if (currentHumidity !== null && currentHumidity >= 70) conditions.push(`ความชื้น ${currentHumidity.toFixed(0)} เปอร์เซ็นต์`);
  if (currentClouds >= 70) conditions.push("เมฆค่อนข้างเยอะ");
  const cloudMotionText = cloudMotion
    ? cloudMotion.bearing === null
      ? `${cloudMotion.layer}แทบไม่เคลื่อนที่`
      : `${cloudMotion.layer}กำลังเคลื่อนไปทาง${cloudMotion.direction} ด้วยความเร็วประมาณ ${cloudMotion.speedKmh.toFixed(0)} กิโลเมตรต่อชั่วโมง`
    : "ยังระบุทิศทางการเคลื่อนของเมฆไม่ได้จากข้อมูลรอบนี้";
  const updatedTime = new Intl.DateTimeFormat("th-TH", {
    timeZone: "Asia/Bangkok", hour: "2-digit", minute: "2-digit", hourCycle: "h23",
  }).format(new Date(now));
  const location = friendlyWeatherLocation(locationLabel);
  const advice = firstRain || hasSevereRainWarning
    ? peakRain >= 7 || severeCode >= 80 ? "ถ้าจะออกไปข้างนอก เตรียมร่มและเผื่อเวลาเดินทางไว้ค่ะ" : "พกร่มติดไว้ก็ดีค่ะ"
    : "ยังออกไปข้างนอกได้ตามปกติค่ะ";
  const halfHourlyBucket = Math.floor(now / (30 * 60 * 1000));
  return {
    provider: "Windy Point Forecast", locationLabel, rainExpected: Boolean(firstRain) || hasSevereRainWarning,
    firstRainAt: firstRain?.timestamp || null, peakRain, peakGust, peakCape, severeCode,
    currentTemperature, minTemperature, maxTemperature, currentHumidity, currentPressure, currentClouds,
    cloudMotion, forecastStepMinutes,
    message: composeWeatherSpeech({
      updatedTime,
      location,
      conditions,
      rainText,
      cloudMotionText,
      risks,
      advice,
      rainExpected: Boolean(firstRain) || hasSevereRainWarning,
      severe: severeCode >= 80 || peakGust >= 17,
      variant: halfHourlyBucket,
    }),
  };
}

async function fetchNearbyEarthquakes(location) {
  const params = new URLSearchParams({
    format: "geojson", starttime: new Date(Date.now() - 24 * 60 * 60 * 1000).toISOString(),
    latitude: String(location.latitude), longitude: String(location.longitude),
    maxradiuskm: "1500", minmagnitude: "3.5", orderby: "time", limit: "50",
  });
  const response = await fetch(`https://earthquake.usgs.gov/fdsnws/event/1/query?${params}`);
  if (!response.ok) throw new Error(`USGS ตอบกลับ ${response.status}`);
  const payload = await response.json();
  return (payload.features || []).map((feature) => {
    const [longitude, latitude, depth] = feature.geometry?.coordinates || [];
    return {
      id: String(feature.id || ""), magnitude: Number(feature.properties?.mag),
      place: String(feature.properties?.place || "ไม่ทราบตำแหน่ง"),
      time: Number(feature.properties?.time), url: String(feature.properties?.url || ""),
      depth: Number(depth),
      distanceKm: haversineKm(location, { latitude: Number(latitude), longitude: Number(longitude) }),
    };
  }).filter((event) => event.id && Number.isFinite(event.magnitude) && Number.isFinite(event.distanceKm));
}

function emitEnvironmentalAlert(alert, options = {}) {
  const signature = String(options.signature || `${alert.kind}:${alert.message}`);
  if (seenEnvironmentalAlerts.has(signature)) return false;
  seenEnvironmentalAlerts.add(signature);
  if (seenEnvironmentalAlerts.size > 200) seenEnvironmentalAlerts.delete(seenEnvironmentalAlerts.values().next().value);
  emitToRenderer("niva:environmental-alert", alert);
  speak(alert.message, {
    title: alert.title || "NIVA เตือนภัย", interrupt: false, critical: Boolean(options.critical),
  });
  return true;
}

async function checkEnvironmentalAlerts({ announceForecast = false, forceAnnouncement = false } = {}) {
  if (!environmentalState.enabled || !environmentalState.location) {
    return { ok: false, needsLocation: true, message: "ต้องอนุญาตตำแหน่งก่อนค่ะ" };
  }
  const location = environmentalState.location;
  const result = { ok: true, checkedAt: new Date().toISOString(), forecast: null, earthquakes: [], errors: [] };
  try {
    const forecast = summarizeWindyForecast(await fetchWindyForecast(location), environmentalState.locationLabel || "ตำแหน่งปัจจุบัน");
    environmentalState.lastForecast = forecast;
    result.forecast = forecast;
    const rainWindow = forecast.firstRainAt ? Math.floor(forecast.firstRainAt / (3 * 60 * 60 * 1000)) : "dry";
    const halfHourlyBucket = Math.floor(Date.now() / ENVIRONMENTAL_ALERT_POLL_MS);
    const isHazard = forecast.severeCode >= 80 || forecast.peakGust >= 17;
    const isNewRainEpisode = forecast.rainExpected && !environmentalState.rainAlertActive;
    if (!forecast.rainExpected) environmentalState.rainAlertActive = false;
    if (forecast.rainExpected) environmentalState.rainAlertActive = true;
    const periodicAnnouncementDue = announceForecast
      && Date.now() - environmentalState.lastForecastAnnouncedAt >= 25 * 60_000;
    if (forceAnnouncement || periodicAnnouncementDue || isNewRainEpisode || (!forecast.rainExpected && isHazard)) {
      const emitted = emitEnvironmentalAlert({ kind: "weather", title: "NIVA Weather", message: forecast.message, forecast }, {
        signature: forceAnnouncement
          ? `weather-manual:${Date.now()}`
          : announceForecast
          ? `weather-30m:${halfHourlyBucket}`
          : isNewRainEpisode
            ? `weather-rain-start:${rainWindow}`
            : `weather-hazard:${forecast.severeCode || 0}:${Math.round(forecast.peakGust)}`,
        critical: forecast.severeCode >= 95,
      });
      if (emitted) environmentalState.lastForecastAnnouncedAt = Date.now();
    }
  } catch (error) {
    result.errors.push(error instanceof Error ? error.message : String(error));
  }
  try {
    const earthquakes = await fetchNearbyEarthquakes(location);
    result.earthquakes = earthquakes;
    for (const event of earthquakes) {
      if (!((event.distanceKm <= 300 && event.magnitude >= 4) || event.magnitude >= 5)) continue;
      const message = `แจ้งเตือนแผ่นดินไหวขนาด ${event.magnitude.toFixed(1)} แมกนิจูด บริเวณ${event.place} ห่างจากคุณประมาณ ${Math.round(event.distanceKm)} กิโลเมตร ลึก ${Math.round(event.depth)} กิโลเมตร เกิดเมื่อ ${thaiDateTime(event.time)} ค่ะ`;
      emitEnvironmentalAlert({ kind: "earthquake", title: "NIVA Earthquake Alert", message, earthquake: event }, {
        signature: `earthquake:${event.id}`, critical: event.distanceKm <= 150 && event.magnitude >= 5,
      });
    }
  } catch (error) {
    result.errors.push(error instanceof Error ? error.message : String(error));
  }
  environmentalState.lastCheckedAt = result.checkedAt;
  saveDesktopPreferences();
  return result;
}

async function updateEnvironmentalLocation(payload) {
  const location = sanitizeLocation(payload);
  if (!location) throw new Error("พิกัดไม่ถูกต้อง");
  environmentalState.enabled = true;
  environmentalState.location = location;
  const geocodedLabel = await reverseGeocodeLocation(location);
  environmentalState.locationLabel = geocodedLabel === "ตำแหน่งปัจจุบัน" && payload?.networkLabel
    ? String(payload.networkLabel).slice(0, 160)
    : geocodedLabel;
  saveDesktopPreferences();
  return checkEnvironmentalAlerts({ announceForecast: true, forceAnnouncement: true });
}

function setEnvironmentalAlertsEnabled(enabled) {
  environmentalState.enabled = Boolean(enabled);
  saveDesktopPreferences();
  return { enabled: environmentalState.enabled, hasLocation: Boolean(environmentalState.location) };
}

function pickPresenceLine(lines) {
  const freshLines = lines.filter((line) => line !== lastPresenceLine);
  const choices = freshLines.length ? freshLines : lines;
  const line = choices[Math.floor(Math.random() * choices.length)];
  lastPresenceLine = line;
  return line;
}

const { presenceDurationLabel } = require("./presence-time");

function reportPresence(payload) {
  if (payload?.reset === true) {
    presenceAbsentSince = 0;
    presenceGreetingReady = false;
    presenceDepartureAnnounced = false;
    presenceObservedAt = 0;
    return { present: null, greetingReady: false };
  }
  const present = typeof payload === "object" ? Boolean(payload?.present) : Boolean(payload);
  const profanityMode = typeof payload === "object" && Boolean(payload?.profanityMode);
  const now = Date.now();
  if (presenceObservedAt && (now < presenceObservedAt || now - presenceObservedAt > 30_000)) {
    presenceAbsentSince = 0;
    presenceGreetingReady = false;
    presenceDepartureAnnounced = false;
  }
  presenceObservedAt = now;
  if (!present) {
    if (!presenceAbsentSince) presenceAbsentSince = now;
    const absentFor = now - presenceAbsentSince;
    if (absentFor >= PRESENCE_ABSENCE_MS) {
      presenceGreetingReady = true;
      if (!presenceDepartureAnnounced) {
        presenceDepartureAnnounced = true;
        const politeLines = [
          "ไอซ์ไปไหนคะ นีว่ารออยู่ตรงนี้นะ",
          "อ้าว ไอซ์เดินไปไหนแล้วคะ กลับมาเรียกนีว่าได้เลย",
          "ไอซ์หายไปไหนเอ่ย นีว่าจะเฝ้าหน้าคอมไว้ให้ค่ะ",
          "ไอซ์ลุกไปแล้วเหรอคะ เดี๋ยวนีว่าดูทางนี้ไว้ให้",
          "ไม่เห็นไอซ์แล้วค่ะ ไปพักสายตาหรือไปหาอะไรดื่มคะ",
          "หน้าคอมว่างแล้วนะคะ ไอซ์ไปทำอะไรอยู่เอ่ย",
          "ไอซ์ออกจากโต๊ะแล้วค่ะ กลับมาเมื่อไรนีว่าจะทักใหม่",
          "หายจากหน้ากล้องแล้วค่ะ ไปยืดเส้นยืดสายก็ดีนะคะ",
        ];
        const roughLines = [
          "ไอซ์หายหัวไปไหนเนี่ย ทิ้งนีว่าเฝ้าคอมอีกแล้ว",
          "อ้าวไอซ์ เดินหนีไปไหนวะ นีว่ายังอยู่ตรงนี้นะ",
          "ไอซ์ไปไหนอีกแล้วเนี่ย กลับมาอย่าลืมบอกด้วย",
          "ลุกหนีไปไหนอีกวะไอซ์ งานบนจอยังมองอยู่เลย",
          "โต๊ะว่างแล้ว ไอซ์แวบไปหาอะไรกินอีกแล้วใช่ไหม",
          "หายตัวเก่งจริงนะไอซ์ ไปไหนก็กลับมาปิดงานด้วย",
          "ไอซ์เผ่นจากหน้าคอมแล้ว นีว่าเฝ้าให้ก็ได้วะ",
          "ไปพักก็บอกกันบ้างไอซ์ อย่าปล่อยนีว่านั่งคุยกับจอ",
        ];
        void speak(pickPresenceLine(profanityMode ? roughLines : politeLines), {
          title: "NIVA Presence",
          interrupt: false,
          critical: true,
        });
      }
    }
    return { present: false, greetingReady: presenceGreetingReady, departed: presenceDepartureAnnounced };
  }
  presenceLastSeenAt = now;
  const absentFor = presenceAbsentSince ? now - presenceAbsentSince : 0;
  presenceAbsentSince = 0;
  if (presenceGreetingReady && now - lastPresenceGreetingAt >= PRESENCE_GREETING_COOLDOWN_MS) {
    presenceGreetingReady = false;
    presenceDepartureAnnounced = false;
    lastPresenceGreetingAt = now;
    const awayLabel = `${presenceDurationLabel(absentFor)} นับจากที่กล้องเริ่มตรวจไม่พบ`;
    const politeLines = [
      `ไอซ์กลับมาแล้ว ไปไหนมาคะ หายไป${awayLabel}`,
      `กลับมาแล้วเหรอคะไอซ์ นีว่ารออยู่ตั้ง${awayLabel}`,
      `ยินดีต้อนรับกลับค่ะไอซ์ เมื่อกี้ไปทำอะไรมา หายไป${awayLabel}`,
      `ไอซ์กลับมาหน้าคอมแล้วค่ะ ไปพักมาหรือไปทำอะไรมา หายไป${awayLabel}`,
      `เห็นไอซ์แล้วค่ะ รอบนี้หายไป${awayLabel} กลับมาลุยต่อกันนะคะ`,
      `กลับมาประจำโต๊ะแล้วนะคะ เมื่อกี้ไอซ์หายไป${awayLabel}`,
      `นีว่าเห็นไอซ์กลับมาแล้วค่ะ ไปไหนมาตั้ง${awayLabel}คะ`,
      `กลับมาแล้วค่ะไอซ์ หายไป${awayLabel} ได้พักบ้างก็ดีค่ะ`,
    ];
    const roughLines = [
      `กลับมาแล้วเหรอไอซ์ หายหัวไปตั้ง${awayLabel} ไปไหนมาวะ`,
      `ไอซ์กลับมาสักที ทิ้งนีว่ารอตั้ง${awayLabel} ไปทำอะไรมาเนี่ย`,
      `กลับมาแล้วสินะไอซ์ หายไป${awayLabel} งานยังรออยู่นะเว้ย`,
      `โผล่มาแล้วเหรอไอซ์ หายไป${awayLabel} นึกว่าจะทิ้งงานยาว`,
      `กลับมาประจำการสักทีไอซ์ ไปอู้มา${awayLabel}ใช่ไหมวะ`,
      `เห็นหน้าแล้วไอซ์ หายไป${awayLabel} งานไม่ได้ทำตัวเองนะ`,
      `กลับมาแล้วก็ดีไอซ์ แวบไปไหนมาตั้ง${awayLabel}วะ`,
      `ไอซ์กลับมาแล้ว หายไป${awayLabel} คราวนี้จะนั่งทำต่อไหมเนี่ย`,
    ];
    void speak(pickPresenceLine(profanityMode ? roughLines : politeLines), {
      title: "NIVA Presence",
      interrupt: false,
      critical: true,
    });
    void speakMorningBriefing();
    return { present: true, greeted: true, awayMs: absentFor };
  }
  presenceDepartureAnnounced = false;
  return { present: true, greeted: false };
}

async function readDesktopContext() {
  if (!contextAwarenessEnabled) return { available: false, disabled: true };
  const epoch = contextAwarenessEpoch;
  const frontmost = await new Promise((resolve) => {
    if (process.platform !== "darwin") return resolve({ available: false });
    const script = [
      'tell application "System Events"',
      'set frontProcess to first application process whose frontmost is true',
      'set appName to name of frontProcess',
      'set windowName to ""',
      'try',
      'set windowName to name of front window of frontProcess',
      'end try',
      'return appName & "|||" & windowName',
      'end tell',
    ].join("\n");
    execFile("osascript", ["-e", script], { timeout: 1500 }, (error, stdout) => {
      if (error) return resolve({ available: false, permissionRequired: true });
      const [appName, windowTitle] = String(stdout || "").trim().split("|||");
      resolve({ available: true, appName: appName || "", windowTitle: windowTitle || "", observedAt: new Date().toISOString() });
    });
  });
  if (BROWSERS.has(frontmost.appName)) {
    const browser = frontmost.appName;
    const expression = browser === "Safari" ? "URL of current tab of front window" : "URL of active tab of front window";
    try {
      frontmost.url = await new Promise((resolve, reject) => execFile("osascript", ["-e", `tell application ${JSON.stringify(browser)} to return ${expression}`], { timeout: 1500 }, (error, stdout) => error ? reject(error) : resolve(String(stdout || "").trim())));
    } catch { /* Browser permission may not be granted; app/window metadata is still useful. */ }
  }
  if (!contextAwarenessEnabled || epoch !== contextAwarenessEpoch) return { available: false, disabled: true };
  const context = sanitizeForegroundContext(frontmost);
  if (context.available && BROWSERS.has(context.appName)) {
    try { context.target = await browserTarget(context.appName); } catch { /* Read-only metadata remains available. */ }
  }
  const isNiva = /^(?:niva(?:[ -]desktop)?|electron)$/i.test(context.appName || "") || context.appName === app.getName();
  if (!isNiva && context.available) lastOwnerContext = context;
  if (isNiva && lastOwnerContext && Date.now() - Date.parse(lastOwnerContext.observedAt) < 60_000) {
    return { ...lastOwnerContext, source: "last-owner-window", isCurrent: false };
  }
  if (isNiva) return { available: false, reason: "no_recent_owner_window" };
  return { ...context, source: "foreground-window", isCurrent: true };
}

async function pollDesktopContext() {
  const context = await readDesktopContext();
  trackDesktopActivity(context);
  const signature = `${context.appName || ""}|${context.windowTitle || ""}`;
  if (signature === lastDesktopContext) return;
  lastDesktopContext = signature;
  emitToRenderer("niva:desktop-context", context);
}

function trackDesktopActivity(context) {
  if (!context?.available) return;
  const now = Date.now();
  const dateKey = new Date(now).toLocaleDateString("en-CA", { timeZone: "Asia/Bangkok" });
  const appName = String(context.appName || "");
  if (activityState.dateKey !== dateKey) {
    activityState = { dateKey, appName, startedAt: now, totals: {}, lastBreakAlertAt: 0, lastGithubAlertAt: 0 };
    return;
  }
  if (appName !== activityState.appName) {
    if (activityState.appName && activityState.startedAt) {
      activityState.totals[activityState.appName] = (activityState.totals[activityState.appName] || 0) + now - activityState.startedAt;
    }
    activityState.appName = appName;
    activityState.startedAt = now;
    return;
  }
  const continuousMs = now - activityState.startedAt;
  const isCode = /^(?:Code|Visual Studio Code)$/i.test(appName);
  if (isCode && continuousMs >= 50 * 60_000 && now - activityState.lastBreakAlertAt >= 50 * 60_000) {
    activityState.lastBreakAlertAt = now;
    void speak("ไอซ์เขียนโค้ดต่อเนื่องมาประมาณ 50 นาทีแล้ว พักสายตา ลุกยืดตัว และดื่มน้ำสักหน่อยนะ", { title: "NIVA Routine" });
  }
  if (isCode && continuousMs >= 90 * 60_000 && now - activityState.lastGithubAlertAt >= 90 * 60_000) {
    activityState.lastGithubAlertAt = now;
    void speak("ไอซ์ อย่าลืมตรวจงานแล้ว commit และอัปขึ้น GitHub ด้วยนะ จะได้ไม่หายตอนเครื่องงอแง", { title: "NIVA GitHub Reminder" });
  }
}

async function speakMorningBriefing() {
  const now = new Date();
  if (now.getHours() >= 12) return;
  const dateKey = now.toISOString().slice(0, 10);
  if (lastMorningBriefingDate === dateKey) return;
  lastMorningBriefingDate = dateKey;
  const battery = await readBatteryState();
  const pending = readReminders().filter((item) => item.status === "pending" && Number(item.dueAt) < now.getTime() + 24 * 60 * 60 * 1000);
  const parts = [`สวัสดีตอนเช้าค่ะ วันนี้มีรายการเตือน ${pending.length} รายการ`];
  if (battery.available) parts.push(`แบตเตอรี่ ${battery.percent} เปอร์เซ็นต์`);
  if (pending[0]) parts.push(`รายการถัดไปคือ ${pending[0].message}`);
  speak(parts.join(" "), { title: "NIVA Morning Briefing" });
}

function startAwarenessServices() {
  // Let startup alerts finish before announcing the initial charging state.
  setTimeout(() => void pollBattery(), 8_000);
  pollReminders();
  batteryTimer = setInterval(() => void pollBattery(), BATTERY_POLL_MS);
  reminderTimer = setInterval(pollReminders, REMINDER_POLL_MS);
  void pollDesktopContext();
  desktopContextTimer = setInterval(() => void pollDesktopContext(), 15_000);
  if (socialNotificationsEnabled) void pollSocialNotifications();
  socialNotificationTimer = setInterval(() => void pollSocialNotifications(), SOCIAL_NOTIFICATION_POLL_MS);
  if (environmentalState.enabled && environmentalState.location) void checkEnvironmentalAlerts({ announceForecast: true });
  scheduleHalfHourlyForecasts();
  environmentalHazardTimer = setInterval(
    () => void checkEnvironmentalAlerts({ announceForecast: false }),
    ENVIRONMENTAL_HAZARD_POLL_MS,
  );
}

function scheduleHalfHourlyForecasts() {
  const now = Date.now();
  const nextBoundary = Math.ceil(now / ENVIRONMENTAL_ALERT_POLL_MS) * ENVIRONMENTAL_ALERT_POLL_MS;
  const delay = Math.max(1_000, nextBoundary - now + 500);
  environmentalAlertTimer = setTimeout(() => {
    void checkEnvironmentalAlerts({ announceForecast: true });
    environmentalAlertTimer = setInterval(
      () => void checkEnvironmentalAlerts({ announceForecast: true }),
      ENVIRONMENTAL_ALERT_POLL_MS,
    );
  }, delay);
}

function trayIcon() {
  const svg = `
    <svg xmlns="http://www.w3.org/2000/svg" width="36" height="36" viewBox="0 0 36 36">
      <rect width="36" height="36" rx="10" fill="#17834f"/>
      <path d="M25.8 7.9c.8-.2 1.5.4 1.4 1.2-.4 6-2.5 11.1-6.4 14.9-2.7 2.8-6.3 4.2-10.7 4.3-.8 0-1.3-.7-1-1.4 1.3-4.2 3.5-7.8 6.4-10.9 2.9-3 6.3-5.8 10.3-8.1Z" fill="white"/>
      <circle cx="27" cy="27" r="3" fill="#d1fae5"/>
    </svg>`;
  const image = nativeImage.createFromDataURL(`data:image/svg+xml;base64,${Buffer.from(svg).toString("base64")}`);
  image.setTemplateImage(true);
  return image.resize({ width: 18, height: 18 });
}

function showMainWindow() {
  if (!mainWindow || mainWindow.isDestroyed()) {
    void createWindow();
    return;
  }

  mainWindow.show();
  mainWindow.focus();
}

function createTray() {
  if (tray) return;

  tray = new Tray(trayIcon());
  updateTrayMenu();
  tray.on("click", showMainWindow);
}

function updateTrayMenu() {
  if (!tray) return;
  tray.setToolTip(backgroundAssistantEnabled ? "NIVA is listening on this Mac" : "NIVA microphone is off");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open NIVA", click: showMainWindow },
    {
      label: backgroundAssistantEnabled ? "Turn Off Microphone..." : "Turn On Microphone",
      click: async () => {
        if (backgroundAssistantEnabled) {
          const confirmed = await confirmMicrophoneDisable();
          if (!confirmed) return;
          setBackgroundAssistantState(false);
        } else {
          setBackgroundAssistantState(true);
        }
      },
    },
    {
      label: "Do Not Disturb",
      type: "checkbox",
      checked: doNotDisturbEnabled,
      click: (item) => setDoNotDisturb(item.checked),
    },
    { type: "separator" },
    {
      label: "Quit NIVA",
      click: () => {
        isQuitting = true;
        app.quit();
      },
    },
  ]));
}

async function confirmMicrophoneDisable() {
  const options = {
    type: "question",
    title: "Turn off NIVA microphone?",
    message: "หยุดให้ NIVA ฟังอยู่เบื้องหลังหรือไม่?",
    detail: "เมื่อปิดแล้ว NIVA จะไม่ได้ยินคำเรียกจนกว่าคุณจะเปิดไมโครโฟนอีกครั้งจากแอปหรือเมนู NIVA บน menu bar",
    buttons: ["ฟังต่อ", "ปิดไมโครโฟน"],
    defaultId: 0,
    cancelId: 0,
    noLink: true,
  };
  const result = mainWindow && !mainWindow.isDestroyed()
    ? await dialog.showMessageBox(mainWindow, options)
    : await dialog.showMessageBox(options);
  return result.response === 1;
}

function setBackgroundAssistantState(enabled) {
  backgroundAssistantEnabled = Boolean(enabled);
  if (backgroundAssistantEnabled && backgroundBlockerId === null) {
    backgroundBlockerId = powerSaveBlocker.start("prevent-app-suspension");
  } else if (!backgroundAssistantEnabled && backgroundBlockerId !== null) {
    if (powerSaveBlocker.isStarted(backgroundBlockerId)) {
      powerSaveBlocker.stop(backgroundBlockerId);
    }
    backgroundBlockerId = null;
  }
  updateTrayMenu();
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send("niva:background-assistant-changed", backgroundAssistantEnabled);
  }
  return { enabled: backgroundAssistantEnabled };
}

async function backendIsReady(url = backendUrl, requireCompatible = false) {
  try {
    const endpoint = requireCompatible ? "/health/build" : "/health";
    const response = await fetch(`${url.replace(/\/$/, "")}${endpoint}`);
    if (!response.ok) return false;
    if (!requireCompatible) return true;
    const payload = await response.json();
    return payload?.protocol === BACKEND_PROTOCOL_VERSION;
  } catch {
    return false;
  }
}

async function ensureLocalBackend() {
  function saveEditorConnection() {
    const url = new URL(backendUrl);
    if (url.protocol !== "http:" || !["127.0.0.1", "localhost", "[::1]"].includes(url.hostname)) return;
    const directory = path.join(backendDirectory, "data");
    fs.mkdirSync(directory, {recursive: true, mode: 0o700});
    fs.writeFileSync(path.join(directory, "editor-connection.json"), JSON.stringify({backendUrl: url.origin}), {mode: 0o600});
  }
  if (process.env.NIVA_BACKEND_URL && await backendIsReady(backendUrl)) {
    saveEditorConnection();
    return;
  }

  if (await backendIsReady(backendUrl, true)) { saveEditorConnection(); return; }

  if (!fs.existsSync(backendDirectory)) {
    return;
  }

  let selectedPort = 8000;
  for (let port = 8000; port <= 8010; port += 1) {
    const candidate = `http://127.0.0.1:${port}`;
    if (await backendIsReady(candidate, true)) {
      backendUrl = candidate;
      saveEditorConnection();
      return;
    }
    if (!await backendIsReady(candidate)) {
      selectedPort = port;
      backendUrl = candidate;
      break;
    }
  }

  backendProcess = spawn(
    "uv",
    ["run", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(selectedPort)],
    {
      cwd: backendDirectory,
      env: process.env,
      stdio: process.env.NIVA_DESKTOP_DEBUG === "1" ? "inherit" : "ignore",
    },
  );

  backendProcess.once("exit", () => {
    backendProcess = null;
  });

  for (let attempt = 0; attempt < 40; attempt += 1) {
    await new Promise((resolve) => setTimeout(resolve, 250));
    if (await backendIsReady(backendUrl, true)) {
      saveEditorConnection();
      return;
    }
  }
}

async function loadDashboard(win) {
  if (dashboardUrl) {
    await win.loadURL(dashboardUrl);
    return;
  }

  const localDashboard = dashboardCandidates.find((candidate) => fs.existsSync(candidate));
  if (localDashboard) {
    await win.loadFile(localDashboard);
    return;
  }

  await win.loadURL(
    `data:text/html;charset=utf-8,${encodeURIComponent(`
      <main style="font-family: -apple-system, sans-serif; max-width: 560px; margin: 15vh auto; padding: 32px;">
        <h1>NIVA UI is not built yet</h1>
        <p>Run <code>npm run build:ui</code> inside <code>desktop/niva-desktop</code>, then reopen NIVA.</p>
      </main>
    `)}`,
  );
}

async function createWindow() {
  if (mainWindow && !mainWindow.isDestroyed()) {
    showMainWindow();
    return mainWindow;
  }

  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 960,
    minHeight: 680,
    title: "NIVA Local AI",
    backgroundColor: "#f5fbf7",
    titleBarStyle: "hiddenInset",
    trafficLightPosition: { x: 18, y: 20 },
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      backgroundThrottling: false,
    },
  });
  mainWindow = win;

  win.on("close", (event) => {
    if (process.platform === "darwin" && !isQuitting) {
      event.preventDefault();
      win.hide();
    }
  });

  win.on("closed", () => {
    mainWindow = null;
  });

  win.webContents.setWindowOpenHandler(({ url }) => {
    shell.openExternal(url);
    return { action: "deny" };
  });

  win.webContents.on("did-fail-load", (_event, errorCode, errorDescription, validatedUrl) => {
    console.error("[niva:renderer] failed to load", {
      errorCode,
      errorDescription,
      url: validatedUrl,
    });
  });

  win.webContents.on("render-process-gone", (_event, details) => {
    console.error("[niva:renderer] process exited", details);
  });

  await loadDashboard(win);
  return win;
}

const hasSingleInstanceLock = app.requestSingleInstanceLock();
if (!hasSingleInstanceLock) {
  app.quit();
} else {
  app.on("second-instance", () => showMainWindow());
}

app.whenReady().then(async () => {
  if (!hasSingleInstanceLock) return;
  loadDesktopPreferences();
  ipcMain.handle("niva:backend-url", () => backendUrl);

  ipcMain.handle("niva:ping-backend", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/health`);
      return {
        ok: response.ok,
        status: response.status,
      };
    } catch (error) {
      return {
        ok: false,
        error: error instanceof Error ? error.message : "Backend unavailable",
      };
    }
  });

  ipcMain.handle("niva:model-health", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/health`);
      return await response.json();
    } catch (error) {
      return {
        ok: false,
        error: error instanceof Error ? error.message : "Model health unavailable",
      };
    }
  });

  ipcMain.handle("niva:desktop-state", async () => {
    try {
      const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/desktop`);
      if (!response.ok) {
        throw new Error(`NIVA backend returned ${response.status}`);
      }
      return response.json();
    } catch (error) {
      return {
        focused_app: null,
        running_apps: [],
        error: error instanceof Error ? error.message : "Desktop state unavailable",
      };
    }
  });

  ipcMain.handle("niva:get-models", async () => {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models`);
    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }
    return response.json();
  });

  ipcMain.handle("niva:select-model", async (_event, payload) => {
    const provider = String(payload?.provider || "").trim();
    const model = String(payload?.model || "").trim();

    if (!provider) {
      throw new Error("Model provider is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/select`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        provider,
        model: model || undefined,
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:select-profile", async (_event, payload) => {
    const profile = String(payload?.profile || "").trim();

    if (!profile) {
      throw new Error("Runtime profile is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/models/profile`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        profile,
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:pick-files", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach files to NIVA",
      properties: ["openFile", "multiSelections"],
      filters: [
        { name: "Supported files", extensions: ["txt", "md", "csv", "json", "png", "jpg", "jpeg", "webp", "gif", "pdf", "docx"] },
        { name: "All files", extensions: ["*"] },
      ],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:pick-images", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach images to NIVA",
      properties: ["openFile", "multiSelections"],
      filters: [
        { name: "Images", extensions: ["png", "jpg", "jpeg", "webp", "gif"] },
      ],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:pick-folder", async () => {
    const result = await dialog.showOpenDialog({
      title: "Attach folder to NIVA",
      properties: ["openDirectory"],
    });

    return {
      ok: !result.canceled,
      paths: result.filePaths,
    };
  });

  ipcMain.handle("niva:pick-project", async () => {
    const result = await dialog.showOpenDialog({
      title: "Choose a project for NIVA",
      buttonLabel: "Choose project",
      properties: ["openDirectory", "createDirectory"],
    });

    return {
      ok: !result.canceled && Boolean(result.filePaths[0]),
      path: result.filePaths[0] || "",
    };
  });

  ipcMain.handle("niva:run-command", async (_event, payload) => {
    const command = String(payload?.command || "").trim();
    if (!command) {
      throw new Error("Command is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/os/run`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        command,
        checkpoint: Boolean(payload?.checkpoint),
        context: payload?.context || {},
        source: "desktop-app",
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:list-approvals", async () => {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/approvals`);
    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }
    return response.json();
  });

  ipcMain.handle("niva:decide-approval", async (_event, payload) => {
    const approvalId = String(payload?.id || "").trim();
    if (!approvalId) {
      throw new Error("Approval id is required");
    }

    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/approvals/${approvalId}/decision`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        approved: Boolean(payload?.approved),
      }),
    });

    if (!response.ok) {
      throw new Error(`NIVA backend returned ${response.status}`);
    }

    return response.json();
  });

  ipcMain.handle("niva:open-external", async (_event, url) => {
    const target = String(url || "").trim();
    if (!target || !/^https?:\/\//i.test(target)) {
      throw new Error("A valid http(s) URL is required");
    }
    await shell.openExternal(target);
    return {
      ok: true,
      url: target,
    };
  });

  ipcMain.handle("niva:browser-action", async (_event, payload) => {
    const standalone = ["browser.inspect_context", "browser.tabs", "browser.active_tab"].includes(payload?.type) || String(payload?.type).startsWith("browser.media_");
    const runId = String(payload?.input?.runId || (standalone ? randomUUID() : ""));
    if (!runId) throw new Error("Browser actions require an execution ID");
    if (new EffectReceipts(path.join(app.getPath("userData"), "effect-receipts")).has({ cancelledRun: runId })) throw new Error("Browser run was cancelled");
    let run = browserRuns.get(runId);
    if (!run) {
      if (browserRuns.size >= 500) {
        for (const [id, value] of browserRuns) {
          if (!value.children.size) browserRuns.delete(id);
          if (browserRuns.size < 400) break;
        }
      }
      if (browserRuns.size >= 500) throw new Error("Too many active browser runs");
      run = { cancelled: false, children: new Set(), receipts: new Set(), target: null };
      browserRuns.set(runId, run);
    }
    if (run.cancelled) throw new Error("Browser run cancelled");
    const readOnly = ["browser.inspect_context", "browser.tabs", "browser.active_tab"].includes(payload.type);
    const receipt = createHash("sha256").update(JSON.stringify(payload)).digest("hex");
    if (!readOnly && run.receipts.has(receipt)) throw new Error("Repeated browser effect blocked; inspect state before retrying");
    if (!readOnly) {
      claimDesktopEffect({ runId, type: payload.type, input: payload.input || {} });
      run.receipts.add(receipt);
    }
    const target = run.ownedTarget || payload.input?.expectedTarget;
    const needsTarget = !readOnly && !["browser.navigate_to_url", "browser.open_url"].includes(payload.type) && !String(payload.type).startsWith("browser.media_");
    if (needsTarget && !target) throw new Error("No pinned browser target; focus the intended tab and submit again");
    if (target && needsTarget) {
      const current = await browserTarget(target.browserApp);
      if (JSON.stringify(current) !== JSON.stringify(target)) throw new Error("Browser target changed; submit again");
      run.target = current;
    }
    try {
      return await browserRunContext.run(run, () => executeBrowserAction(payload));
    } finally {
      if (standalone && !payload.input?.runId) browserRuns.delete(runId);
    }
  });
  ipcMain.handle("niva:cancel-desktop-run", (_event, runId) => {
    let run = browserRuns.get(String(runId));
    if (!run) {
      if (browserRuns.size >= 500) return { ok: false };
      run = { cancelled: true, children: new Set(), receipts: new Set(), target: null };
      browserRuns.set(String(runId), run);
    }
    run.cancelled = true;
    try { claimDesktopEffect({ cancelledRun: String(runId) }); } catch { /* Already cancelled. */ }
    for (const child of run.children) child.kill("SIGTERM");
    return { ok: true };
  });
  ipcMain.handle("niva:desktop-action", async (_event, payload) => {
    const runId = String(payload?.input?.runId || randomUUID());
    const ledger = new EffectReceipts(path.join(app.getPath("userData"), "effect-receipts"));
    if (ledger.has({ cancelledRun: runId })) throw new Error("Desktop run was cancelled");
    let run = browserRuns.get(runId);
    if (!run) {
      run = {cancelled: false, children: new Set(), receipts: new Set(), target: null};
      browserRuns.set(runId, run);
    }
    if (run.cancelled) throw new Error("Desktop run cancelled");
    claimDesktopEffect({runId, type: payload.type, input: payload.input || {}});
    return browserRunContext.run(run, () => executeDesktopAction(payload));
  });
  ipcMain.handle("niva:get-social-notifications", () => ({ enabled: socialNotificationsEnabled }));
  ipcMain.handle("niva:set-social-notifications", (_event, enabled) => {
    socialNotificationsEnabled = Boolean(enabled);
    saveDesktopPreferences();
    if (socialNotificationsEnabled) void pollSocialNotifications();
    return { enabled: socialNotificationsEnabled };
  });
  ipcMain.handle("niva:set-privacy-shield", (_event, enabled) => {
    const active = Boolean(enabled);
    if (mainWindow && !mainWindow.isDestroyed()) {
      mainWindow.setContentProtection(active);
      if (active) mainWindow.minimize();
      else if (mainWindow.isMinimized()) mainWindow.restore();
    }
    return { enabled: active };
  });

  ipcMain.handle("niva:request-media-permission", async (_event, mediaType) => {
    const requested = mediaType === "camera" ? "camera" : "microphone";
    if (process.platform !== "darwin") return true;
    const current = systemPreferences.getMediaAccessStatus(requested);
    if (current === "granted") return true;
    if (current === "denied" || current === "restricted") return false;
    return systemPreferences.askForMediaAccess(requested);
  });

  ipcMain.handle("niva:confirm-microphone-disable", confirmMicrophoneDisable);

  ipcMain.handle("niva:set-background-assistant", (_event, enabled) => {
    return setBackgroundAssistantState(enabled);
  });

  ipcMain.handle("niva:speak", async (_event, payload) => {
    const options = { ...(payload || {}), title: payload?.title || "NIVA Voice" };
    return speak(payload?.text, options);
  });
  ipcMain.handle("niva:set-speech-muted", (_event, muted) => setSpeechOutputMuted(muted));
  ipcMain.handle("niva:stop-speaking", () => stopSpeaking());
  ipcMain.handle("niva:voice-diagnostic", (_event, payload) => writeVoiceDiagnostic(payload));

  ipcMain.handle("niva:battery-status", () => readBatteryState());
  ipcMain.handle("niva:system-temperature", () => readSystemTemperature());
  ipcMain.handle("niva:suppress-full-charge-nag", () => suppressFullChargeNag());
  ipcMain.handle("niva:set-low-power-mode", (_event, enabled) => setLowPowerMode(enabled));
  ipcMain.handle("niva:list-reminders", () => readReminders());
  ipcMain.handle("niva:create-reminder", (_event, payload) => createReminder(payload));
  ipcMain.handle("niva:cancel-reminder", (_event, id) => {
    const reminders = readReminders();
    const reminder = reminders.find((item) => item.id === String(id));
    if (!reminder) throw new Error("Reminder not found");
    reminder.status = "cancelled";
    writeReminders(reminders);
    return reminder;
  });
  ipcMain.handle("niva:report-presence", (_event, payload) => reportPresence(payload));
  ipcMain.handle("niva:get-dnd", () => ({ enabled: doNotDisturbEnabled }));
  ipcMain.handle("niva:set-dnd", (_event, enabled) => setDoNotDisturb(enabled));
  ipcMain.handle("niva:biometric-list", () => readBiometricProfiles().map(({ embedding, ...profile }) => profile));
  ipcMain.handle("niva:biometric-enroll", (_event, payload) => enrollBiometric(payload));
  ipcMain.handle("niva:biometric-match", (_event, payload) => matchBiometric(payload?.kind === "voice" ? "voice" : "face", payload?.embedding));
  ipcMain.handle("niva:biometric-clear", () => {
    writeBiometricProfiles([]);
    return { ok: true };
  });
  ipcMain.handle("niva:desktop-context", () => readDesktopContext());
  ipcMain.handle("niva:context-awareness", (_event, enabled) => {
    contextAwarenessEpoch += 1;
    contextAwarenessEnabled = enabled === true;
    lastOwnerContext = null;
    lastDesktopContext = "";
    if (contextAwarenessEnabled) void pollDesktopContext();
    return { enabled: contextAwarenessEnabled };
  });
  ipcMain.handle("niva:routine-status", () => routineStatus());
  ipcMain.handle("niva:list-daily-plans", () => readDailyPlans());
  ipcMain.handle("niva:create-daily-plan", (_event, payload) => createDailyPlan(payload));
  ipcMain.handle("niva:morning-briefing", () => speakMorningBriefing());
  ipcMain.handle("niva:environmental-status", () => ({
    ...environmentalState,
    hasWindyKey: Boolean(readProjectEnv("WINDY_POINT_FORECAST_API_KEY") || readProjectEnv("WINDY_API_KEY")),
    hasGoogleMapsKey: Boolean(readProjectEnv("GOOGLE_MAPS_API_KEY")),
  }));
  ipcMain.handle("niva:approximate-environmental-location", () => approximateNetworkLocation());
  ipcMain.handle("niva:update-environmental-location", (_event, payload) => updateEnvironmentalLocation(payload));
  ipcMain.handle("niva:check-environmental-alerts", (_event, payload) => checkEnvironmentalAlerts(payload || {}));
  ipcMain.handle("niva:set-environmental-alerts", (_event, enabled) => setEnvironmentalAlertsEnabled(enabled));

  session.defaultSession.setPermissionRequestHandler((webContents, permission, callback) => {
    const pageUrl = webContents.getURL();
    const isLocalRenderer = pageUrl.startsWith("file://") || pageUrl.startsWith("http://127.0.0.1") || pageUrl.startsWith("http://localhost");
    callback(isLocalRenderer && ["media", "microphone", "camera", "geolocation"].includes(permission));
  });
  session.defaultSession.setPermissionCheckHandler((webContents, permission) => {
    const pageUrl = webContents?.getURL?.() || "";
    const isLocalRenderer = pageUrl.startsWith("file://") || pageUrl.startsWith("http://127.0.0.1") || pageUrl.startsWith("http://localhost");
    return isLocalRenderer && ["media", "microphone", "camera", "geolocation"].includes(permission);
  });
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    const headers = { ...details.responseHeaders };
    if (details.url.startsWith("file://") || details.url.startsWith("http://127.0.0.1") || details.url.startsWith("http://localhost")) {
      headers["Content-Security-Policy"] = [
        "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; media-src 'self' blob:; connect-src 'self' http://127.0.0.1:8000 http://localhost:8000; font-src 'self' data:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'",
      ];
    }
    callback({ responseHeaders: headers });
  });

  await ensureLocalBackend();
  createTray();
  await createWindow();
  startAwarenessServices();

  globalShortcut.register("CommandOrControl+Shift+Space", showMainWindow);

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    }
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

app.on("before-quit", () => {
  isQuitting = true;
  globalShortcut.unregisterAll();
  if (backgroundBlockerId !== null && powerSaveBlocker.isStarted(backgroundBlockerId)) {
    powerSaveBlocker.stop(backgroundBlockerId);
  }
  if (backendProcess && !backendProcess.killed) {
    backendProcess.kill("SIGTERM");
  }
  if (batteryTimer) clearInterval(batteryTimer);
  if (reminderTimer) clearInterval(reminderTimer);
  if (desktopContextTimer) clearInterval(desktopContextTimer);
  if (socialNotificationTimer) clearInterval(socialNotificationTimer);
  if (environmentalAlertTimer) clearInterval(environmentalAlertTimer);
  if (environmentalHazardTimer) clearInterval(environmentalHazardTimer);
});
