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
const { parseSocialNotifications } = require("./social-notifications");
const { assessTemperature, parseMacmonTemperature, parsePowermetricsTemperature } = require("./system-temperature");
const { composeWeatherSpeech } = require("./weather-speech");
const { naturalizeSpeechText } = require("./natural-speech");
const { cloudMotionFromWind } = require("./weather-motion");
const { startYouTubePlayback } = require("./youtube-autoplay");
const { verifyApplicationState, verifyVolumeState } = require("./application-postcondition");
const { activateChromeTabScript } = require("./chrome-tab-script");
const { BROWSERS, sanitizeForegroundContext } = require("./foreground-context");
const { collectContextInventory } = require("./context-inventory");
const { contextPermissionSnapshot, contextSettingsLink } = require("./context-permissions");
const { RoutineMemory } = require("./routine-memory");
const { composeAssistantSnapshot, briefingText } = require("./assistant-snapshot");
const { NivaPresence } = require("./niva-presence");
const { parseAppNames, closeAllUserApps } = require("./close-all-apps");
const { runYouTubeMedia } = require("./youtube-media");
const { configureLaunchAgent } = require("./login-startup");
const mediaConversationTargets = new Map();
const { VoiceMediaDuck } = require("./voice-media-duck");
const { browserActionPolicy } = require("./browser-action-policy");
const { ownedBrowserTarget } = require("./browser-owned-target");
const voiceMediaDuck = new VoiceMediaDuck(runAppleScript);
let contextAwarenessEnabled = false;
let contextSetupComplete = false;
let contextAwarenessEpoch = 0;
let lastOwnerContext = null;

// Chromium keeps the local Shape Detection API behind this switch on some macOS builds.
app.commandLine.appendSwitch("enable-experimental-web-platform-features");

const dashboardUrl = process.env.NIVA_DASHBOARD_URL || "";
const hasSingleInstanceLock = app.requestSingleInstanceLock();
const BACKEND_PROTOCOL_VERSION = "2026-11-02-reliability-runtime-v85";
const primaryLocalModel = String(process.env.NIVA_PRIMARY_LOCAL_MODEL || 'qwen3:8b').trim();
const {readCloudTextProfile,cloudTextEnvironment}=require('./cloud-text-profile');
const cloudProfilePath=path.join(app.getPath('userData'),'cloud-text.json');
let backendUrl = process.env.NIVA_BACKEND_URL || "http://127.0.0.1:8000";
const projectRoot = path.resolve(__dirname, "../../..");
const { resolveBackendDirectory, uvExecutable } = require("./packaged-runtime");
const backendDirectory = resolveBackendDirectory({
  resources: process.resourcesPath,
  userData: app.getPath("userData"),
  projectRoot,
  isPackaged: app.isPackaged,
  hasSingleInstanceLock,
});
const { backendHeaders, isBackendTarget, compatibleBackendBuild } = require("./backend-connection");
const apiTokenPath = path.join(backendDirectory, "data", "api-token");
function fetch(url, options = {}) {
  if (!isBackendTarget(String(url), backendUrl)) return globalThis.fetch(url, options);
  return globalThis.fetch(url, { ...options, redirect: "error",
    headers: backendHeaders(String(url), backendUrl, apiTokenPath, options.headers) });
}
const dashboardCandidates = [
  path.join(process.resourcesPath, "frontend", "out", "index.html"),
  path.join(projectRoot, "frontend", "out", "index.html"),
];
let backendProcess = null;
let backendStartupError = "";
let backendEnsurePromise = null;
let backendWatchdogTimer = null;
let backendHealthFailures = 0;
let watchdogTicks = 0;
const componentHealth = {
  backend: { ok: false, failures: 0 },
  model: { ok: null, failures: 0 },
  browser: { ok: null, failures: 0 },
};
let mainWindow = null;
let tray = null;
let isQuitting = false;
let shouldStartHidden = process.argv.includes("--background");
let backgroundBlockerId = null;
let backgroundAssistantEnabled = true;
let openAtLoginEnabled = true;
let loginStartupWarning = '';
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
let presenceLastSeenAt = 0;
let presenceAbsentSince = 0;
let presenceObservedAt = 0;
let presenceGreetingReady = false;
let presenceDepartureAnnounced = false;
let lastPresenceLine = "";

const BATTERY_POLL_MS = 60_000;
const SOCIAL_NOTIFICATION_POLL_MS = 15_000;
const ENVIRONMENTAL_ALERT_POLL_MS = 30 * 60_000;
const ENVIRONMENTAL_HAZARD_POLL_MS = 2 * 60_000;
const REMINDER_POLL_MS = 2_000;
const DESKTOP_CONTEXT_POLL_MS = 45_000;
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
const routineMemory = new RoutineMemory(path.join(app.getPath("userData"), "niva-observed-routines.json"));
const nivaPresence = new NivaPresence();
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

function readFishEnv(name) {
  let source=path.join(projectRoot,'backend','.env');
  try{source=JSON.parse(fs.readFileSync(path.join(__dirname,'../source-env.json'),'utf8')).path;}catch{}
  if(typeof source==='string'&&path.isAbsolute(source)&&fs.existsSync(source)){
    const content=fs.readFileSync(source,'utf8');
    const line=content.split(/\r?\n/).find(item=>item.trim().startsWith(`${name}=`));
    return line?line.slice(line.indexOf('=')+1).trim().replace(/^['"]|['"]$/g,''):'';
  }
  return readProjectEnv(name);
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
  const script = `tell application "Google Chrome"\nset musicWindow to first window whose id is ${Number(windowId)}\nset musicTab to first tab of musicWindow whose id is ${Number(tabId)}\nset resultText to execute musicTab javascript ${JSON.stringify(source)}\nreturn resultText\nend tell`;
  try {
    return await runAppleScript(script);
  } catch (error) {
    const message = String(error?.message || error);
    if (/can't get|invalid index|no open window|no longer available|-1728/i.test(message)) {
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

const volumeUndo = new (require("./volume-undo").VolumeUndo)();

async function adjustSystemVolume(input) {
  const before = Number(await runAppleScript("return output volume of (get volume settings)"));
  const hasAbsolute = input.volume != null || input.level != null;
  const requested = Number(input.volume ?? input.level ?? 0);
  const delta = Number(input.delta ?? 0);
  const script = hasAbsolute
    ? `set targetVolume to ${Math.max(0, Math.min(100, requested))}\nset volume output volume targetVolume\nreturn targetVolume`
    : `set currentVolume to output volume of (get volume settings)\nset targetVolume to currentVolume + ${Math.max(-100, Math.min(100, delta))}\nif targetVolume < 0 then set targetVolume to 0\nif targetVolume > 100 then set targetVolume to 100\nset volume output volume targetVolume\nreturn targetVolume`;
  const raw = await runAppleScript(script);
  const target = Number(raw);
  const volume = Number(await runAppleScript("return output volume of (get volume settings)"));
  const verification = verifyVolumeState(target, volume);
  if (verification.passed) volumeUndo.record(input.mediaContextKey, before, volume);
  return { ok: verification.passed, volume, verification, fallback: "system",
    message: verification.passed ? `ปรับเสียงเครื่องเป็น ${volume} เปอร์เซ็นต์` : "ส่งคำสั่งปรับเสียงแล้ว แต่ยังยืนยันระดับเสียงไม่ได้ค่ะ" };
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
      });
    }
    const verified = Number.isFinite(opened.windowId) && Number.isFinite(opened.tabId);
    const run = browserRunContext.getStore();
    if (verified && run) {
      // The user is free to focus another tab while YouTube loads. Ownership is
      // the exact tab NIVA created/reused, not whichever tab happens to be
      // frontmost after the asynchronous playback verification finishes.
      run.ownedTarget = ownedBrowserTarget("Google Chrome", opened, url);
    }
    const playbackVerified = !input.musicRequest || (!isYouTubeWatch && !isYouTubeSearch) || Boolean(playback?.ok);
    return {
      ok: verified && playbackVerified,
      verified: verified && playbackVerified,
      action,
      windowId: opened.windowId,
      tabId: opened.tabId,
      reused: opened.reused,
      navigationVerified: verified,
      url,
      musicRequest: Boolean(input.musicRequest),
      playbackStage: playback?.stage,
      playbackStarted: Boolean(playback?.ok),
      playing: Boolean(playback?.ok && playback?.stage === "playing"),
      audible: playback?.ok ? playback?.audible !== false : undefined,
      selectedTitle: playback?.ok ? playback.selectedTitle : undefined,
      playbackVideoId: playback?.ok ? playback.videoId : undefined,
      selectedViews: playback?.ok ? playback.selectedViews ?? input.views : undefined,
      selection: playback?.ok ? playback.selection ?? input.selection : undefined,
      selectionScope: 'observed_or_returned_relevant_candidates_not_all_youtube',
      message: playback?.ok
        ? `เปิดและเริ่มเล่น${playback.selectedTitle ? ` ${playback.selectedTitle}` : "เพลง"}แล้ว`
        : playback?.message || `เปิด ${url}`,
    };
  }
  if (!await confirmBrowserAction(action, input)) {
    return { ok: false, cancelled: true, action, message: "ผู้ใช้ยกเลิกคำสั่งบนเบราว์เซอร์" };
  }

  if (action === "browser.press") throw new Error("Global keystrokes are disabled; use a targeted browser control");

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
        mediaTitle: String(navigator.mediaSession?.metadata?.title || (
          /(^|\\.)netflix\\.com$/i.test(location.hostname) && location.pathname.startsWith('/watch/')
            ? document.querySelector('[data-uia="video-title"], .video-title h4, .ellipsize-text h4')?.textContent || ''
            : ''
        )).trim().slice(0, 300),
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
    if (${JSON.stringify(action)} === 'browser.presentation_step') {
      const direction = input.direction === 'previous' ? 'previous' : 'next';
      const labels = direction === 'previous'
        ? ['previous', 'previous slide', 'back', 'ก่อนหน้า', 'สไลด์ก่อนหน้า']
        : ['next', 'next slide', 'ถัดไป', 'สไลด์ถัดไป'];
      const controls = [...document.querySelectorAll('button, [role="button"], [aria-label], [title]')].filter((item) => {
        const style = getComputedStyle(item);
        const rect = item.getBoundingClientRect();
        return style.display !== 'none' && style.visibility !== 'hidden' && rect.width > 0 && rect.height > 0;
      });
      const control = controls.find((item) => {
        const label = norm(item.getAttribute('aria-label') || item.getAttribute('title') || item.textContent);
        return labels.some((candidate) => label === candidate || label.includes(candidate));
      });
      if (control) {
        control.click();
        return JSON.stringify({ ok: true, verified: true, direction, method: 'control', message: direction === 'next' ? 'ไปสไลด์ถัดไปแล้ว' : 'กลับไปสไลด์ก่อนหน้าแล้ว' });
      }
      const key = direction === 'next' ? 'ArrowRight' : 'ArrowLeft';
      const target = document.activeElement || document.body;
      const options = { key, code: key, bubbles: true, cancelable: true };
      target.dispatchEvent(new KeyboardEvent('keydown', options));
      target.dispatchEvent(new KeyboardEvent('keyup', options));
      return JSON.stringify({ ok: true, verified: false, direction, method: 'targeted-key-event', message: 'ส่งคำสั่งเปลี่ยนสไลด์ไปยังแท็บเป้าหมายแล้ว' });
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
  const mediaContextKey = typeof input.mediaContextKey === "string" && input.mediaContextKey.length <= 100 ? input.mediaContextKey : "";
  let mediaMemory = null;
  if (mediaAction && mediaContextKey) {
    if (!mediaConversationTargets.has(mediaContextKey)) {
      if (mediaConversationTargets.size >= 100) mediaConversationTargets.delete(mediaConversationTargets.keys().next().value);
      mediaConversationTargets.set(mediaContextKey, {});
    }
    mediaMemory = mediaConversationTargets.get(mediaContextKey);
  }
  let raw;
  try {
    raw = mediaAction ? await runYouTubeMedia(source, runAppleScript, action, mediaMemory) : await runChromeJavaScript(source, action === "browser.inspect_context" ? input.browserApp || "Google Chrome" : "Google Chrome");
  } catch (error) {
    const message = String(error?.message || error);
    if (mediaAction) {
      return {ok: false, action, message: /target changed|Browser stopped|Private window excluded|can't get|invalid index/i.test(message)
        ? "แท็บเพลงเปลี่ยนไปหรือเข้าถึงไม่ได้ระหว่างทำงานค่ะ จึงยังยืนยันผลไม่ได้ ลองสั่งใหม่อีกครั้ง"
        : "ยังเข้าถึงตัวเล่น YouTube เพื่อตรวจผลไม่ได้ค่ะ ตรวจสิทธิ์ Automation และ Allow JavaScript from Apple Events ของเบราว์เซอร์ก่อน ยังไม่ยืนยันว่าเปลี่ยนการเล่นเพลงแล้ว"};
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
    return { ok: false, action, message: "เครื่องมือส่งผลที่ตรวจสอบไม่ได้ค่ะ ยังไม่ยืนยันว่าคำสั่งสำเร็จ" };
  }
}

async function executeDesktopAction(payload) {
  const action = String(payload?.type || "");
  const input = payload?.input && typeof payload.input === "object" ? payload.input : {};
  const appName = String(input.app || "").trim();
  if (action === "desktop.close_all_apps") {
    const raw = await runAppleScript('tell application "System Events" to get name of every application process whose background only is false');
    const targets = parseAppNames(raw);
    if (!targets.length) {
      return { ok: true, action, message: "ไม่มีแอปผู้ใช้อื่นที่ต้องปิดค่ะ", verification: { passed: true, action, evidence_level: "action_postcondition", remaining: [] } };
    }
    const options = {
      type: "warning",
      title: "ปิดแอปผู้ใช้ทั้งหมด?",
      message: `จะขอปิด ${targets.length} แอปแบบสุภาพ`,
      detail: `${targets.join(", ")}\n\nแอปที่มีงานยังไม่บันทึกอาจแสดงหน้าต่างถามบันทึก นีว่าจะไม่บังคับปิด และจะเว้น NIVA, Finder กับโปรเซสระบบไว้`,
      buttons: ["ยกเลิก", "ปิดแอปเหล่านี้"],
      defaultId: 0,
      cancelId: 0,
      noLink: true,
    };
    const confirmation = mainWindow && !mainWindow.isDestroyed()
      ? await dialog.showMessageBox(mainWindow, options)
      : await dialog.showMessageBox(options);
    if (confirmation.response !== 1) return { ok: false, cancelled: true, action, message: "ผู้ใช้ยกเลิกการปิดแอปทั้งหมด" };
    if (browserRunContext.getStore()?.cancelled) throw new Error("Desktop run cancelled while awaiting approval");
    const result = await closeAllUserApps(runAppleScript);
    const verification = { passed: result.passed, action, evidence_level: "action_postcondition", remaining: result.remaining };
    return {
      ok: result.passed,
      action,
      verification,
      message: result.passed
        ? `ปิดแอปผู้ใช้ ${result.requested.length} แอปและตรวจแล้วค่ะ`
        : `ส่งคำสั่งปิดแล้ว แต่ยังเหลือ ${result.remaining.join(", ") || result.failed.join(", ")} ซึ่งอาจกำลังรอให้บันทึกงานค่ะ`,
    };
  }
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
  const verification = await verifyApplicationState(appName, action === "desktop.open_app", async script => {
    if (browserRunContext.getStore()?.cancelled) throw new Error("Desktop run cancelled before verification");
    return runAppleScript(script);
  });
  return { ok: verification.passed, action, app: appName, verification,
    message: verification.passed ? `${verb} ${appName} แล้ว` : `ส่งคำสั่ง${verb} ${appName} แล้ว แต่ยังยืนยันสถานะไม่ได้ค่ะ` };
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
  return { dateKey: activityState.dateKey, currentApp: activityState.appName, currentSince: activityState.startedAt, totals, memory: routineMemory.summary(now) };
}

async function completeRoutineStatus() {
  const local = routineStatus();
  try {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/os/activity/routine`, { signal: AbortSignal.timeout(2500) });
    if (response.ok) return { ...local, interactionRoutine: (await response.json()).observed_routine };
  } catch { /* App observations remain available while the backend restarts. */ }
  return local;
}

async function assistantSnapshot() {
  const [routine, desktop] = await Promise.all([
    completeRoutineStatus(),
    readDesktopContext().catch(() => ({ available: false })),
  ]);
  let modelRoles = null;
  try {
    const response = await fetch(`${backendUrl.replace(/\/$/, "")}/runtime/model-roles`, { signal: AbortSignal.timeout(2500) });
    if (response.ok) modelRoles = await response.json();
  } catch { /* Model readiness stays unknown rather than guessed. */ }
  return composeAssistantSnapshot({
    routine,
    reminders: readReminders(),
    plans: readDailyPlans(),
    desktop,
    modelRoles,
    presence: presenceSnapshot(),
    privacy: {
      contextAwareness: contextAwarenessEnabled,
      speechMuted: speechOutputMuted,
      cloudTextConfigured: Boolean(readProjectEnv("GEMINI_API_KEY") || readProjectEnv("TYPHOON_API_KEY") || readProjectEnv("GROQ_API_KEY")),
    },
  });
}

function presenceSnapshot() {
  return nivaPresence.snapshot({
    backgroundEnabled: backgroundAssistantEnabled,
    contextAwareness: contextAwarenessEnabled,
    speechMuted: speechOutputMuted,
    doNotDisturb: doNotDisturbEnabled,
    assistantBusy: nativeSpeechActivityCount > 0,
  });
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
    doNotDisturbEnabled = false;
    speechOutputMuted = Boolean(value.speechOutputMuted);
    openAtLoginEnabled = value.openAtLoginEnabled !== false;
    environmentalState.enabled = value.environmentalAlertsEnabled !== false;
    environmentalState.location = sanitizeLocation(value.environmentalLocation) || environmentalState.location;
    environmentalState.locationLabel = String(value.environmentalLocationLabel || environmentalState.locationLabel).slice(0, 160);
    environmentalState.rainAlertActive = Boolean(value.environmentalRainAlertActive);
    environmentalState.lastForecastAnnouncedAt = Number(value.environmentalLastForecastAnnouncedAt || 0);
    socialNotificationsEnabled = value.socialNotificationsEnabled !== false;
    contextAwarenessEnabled = value.contextAwarenessEnabled === true;
    contextSetupComplete = value.contextSetupComplete === true;
  } catch {
    doNotDisturbEnabled = false;
  }
}

function saveDesktopPreferences() {
  fs.mkdirSync(path.dirname(preferencesPath()), { recursive: true });
  fs.writeFileSync(preferencesPath(), JSON.stringify({
    doNotDisturb: doNotDisturbEnabled,
    speechOutputMuted,
    openAtLoginEnabled,
    environmentalAlertsEnabled: environmentalState.enabled,
    environmentalLocation: environmentalState.location,
    environmentalLocationLabel: environmentalState.locationLabel,
    environmentalRainAlertActive: environmentalState.rainAlertActive,
    environmentalLastForecastAnnouncedAt: environmentalState.lastForecastAnnouncedAt,
    socialNotificationsEnabled,
    contextAwarenessEnabled,
    contextSetupComplete,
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
  doNotDisturbEnabled = false;
  saveDesktopPreferences();
  updateTrayMenu();
  emitToRenderer("niva:dnd-changed", doNotDisturbEnabled);
  return { enabled: doNotDisturbEnabled };
}

function readReminders(strict=false) {
  try {
    const parsed = JSON.parse(fs.readFileSync(remindersPath(), "utf8"));
    if(!Array.isArray(parsed))throw Error('Invalid reminder store');
    return parsed;
  } catch(error) {
    if(strict&&error.code!=='ENOENT')throw Error('ยังอ่านรายการแจ้งเตือนในเครื่องไม่ได้ค่ะ');
    return [];
  }
}

function writeReminders(reminders) {
  const target = remindersPath();
  fs.mkdirSync(path.dirname(target), { recursive: true });
  const temporary = `${target}.tmp`;
  fs.writeFileSync(temporary, JSON.stringify(reminders, null, 2), { mode: 0o600 });
  fs.renameSync(temporary, target);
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


function compactSpeechText(text) {
  return naturalizeSpeechText(text)
    .replace(/https?:\/\/\S+/gi, "")
    .replace(/[⭐🌟😊🙂🤔]+/gu, "")
    .replace(/\s+/g, " ")
    .replace(/([.!?])\1+/g, "$1")
    .trim();
}


const localSpeechOutput = require("./local-speech").createLocalSpeech();
const speechRenderer = require('./fish-speech').createFishSpeech({
  profile:path.join(app.getPath('userData'),'fish-voice.json'),
  diagnostic:detail=>writeVoiceDiagnostic({stage:'tts.fish',detail}),
  readConfig:()=>({enabled:readFishEnv('FISH_TTS_ENABLED').toLowerCase()==='true',
    api_key:readFishEnv('FISH_API_KEY'),reference_id:readFishEnv('FISH_VOICE_ID'),
    model:readFishEnv('FISH_TTS_MODEL')||'s2-pro'}),
  local:require('./speech-renderer').createSpeechRenderer(),
});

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
  const delegated=emitToRenderer("niva:speak", { text: message, interrupt: Boolean(options.interrupt),
    ...(options.reminderId?{reminderId:options.reminderId,deliveryId:options.deliveryId}:{}) });
  if (delegated) nivaPresence.noteSpoken();
  return Promise.resolve({ ok: delegated, delegated });
}

function setSpeechOutputMuted(muted) {
  speechOutputMuted = Boolean(muted);
  if (speechOutputMuted) stopSpeaking();
  saveDesktopPreferences();
  return { muted: speechOutputMuted };
}

function stopSpeaking() {
  speechRenderer.stop();
  localSpeechOutput.stop();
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
    fullChargeReminder.reset();
    if(state.percent<100)speak(`ไอซ์เสียบชาร์จแล้วค่ะ ตอนนี้แบต ${state.percent} เปอร์เซ็นต์`, { title: "NIVA Battery", critical: true });
  }

  void fullChargeReminder.poll(state).catch(()=>{});

  if (!state.charging && wasCharging) {
    fullChargeNagSuppressed = false;
    fullChargeReminder.reset();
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
  const currentLowPower = await lowPowerController.read();
  if (currentLowPower.available && currentLowPower.enabled) {
    const result = { ok: true, enabled: true, alreadyEnabled: true, unchanged: true, verified: true };
    speak(`แบตเตอรี่เหลือ ${state.percent} เปอร์เซ็นต์ค่ะ โหมดประหยัดพลังงานเปิดอยู่แล้วค่ะ`, { title: "NIVA Battery", interrupt: false, critical: level <= 10 });
    emitToRenderer("niva:low-power-auto", { ...state, level, result });
    return;
  }
  const message = level === 50
    ? `แบตเตอรี่เหลือ ${state.percent} เปอร์เซ็นต์ค่ะ ควรเตรียมเสียบชาร์จนะคะ`
    : `แบตเตอรี่เหลือ ${state.percent} เปอร์เซ็นต์ค่ะ ควรเสียบชาร์จค่ะ`;
  if (shouldAutoSave) {
    const result = await setLowPowerMode(true);
    emitToRenderer("niva:low-power-auto", { ...state, level, result });
    const outcome = result.ok ? result.alreadyEnabled ? "โหมดประหยัดพลังงานเปิดอยู่แล้วค่ะ" : "เปิดโหมดประหยัดพลังงานและตรวจสอบแล้วค่ะ"
      : "ยังเปิดโหมดประหยัดพลังงานไม่สำเร็จค่ะ ตรวจสิทธิ์ผู้ดูแลระบบด้วยนะคะ";
    speak(`${message} ${outcome}`, { title: "NIVA Battery", interrupt: false, critical: level <= 10 });
  }
  if (!shouldAutoSave && lastBatteryPromptLevel !== level) {
    speak(message, { title: "NIVA Battery", interrupt: false });
    lastBatteryPromptLevel = level;
    emitToRenderer("niva:battery-action", { ...state, level, message });
  }
}

function suppressFullChargeNag() {
  fullChargeNagSuppressed = true;
  fullChargeReminder.reset();
  return { ok: true, suppressed: true };
}

const fullChargeReminder = new (require('./full-charge-reminder').FullChargeReminder)({
  generate: async payload => {
    const response=await fetch(`${backendUrl.replace(/\/$/,'')}/runtime/battery/full-charge-message`, {
      method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(payload), signal:AbortSignal.timeout(7000),
    });
    if(!response.ok)return null;
    return (await response.json()).text;
  },
  readState:readBatteryState,
  allowed:()=>!isQuitting&&!fullChargeNagSuppressed&&!speechOutputMuted&&!doNotDisturbEnabled,
  speak:(text,source)=>{
    writeVoiceDiagnostic({stage:'battery.full_reminder',detail:source});
    return speak(text,{title:'NIVA Battery Full',interrupt:false});
  },
});

const lowPowerController = require("./low-power").createLowPowerController({
  platform: process.platform,
  run: (file, args) => new Promise((resolve, reject) => {
    execFile(file, args, { timeout: 120_000 }, (error, stdout) => error ? reject(error) : resolve(stdout));
  }),
});

function setLowPowerMode(enabled) { return lowPowerController.set(enabled); }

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
  for (const { appName, sender, text } of parseSocialNotifications(lines)) {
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
  try{
    require('./reminder-policy').deliverDueReminders({
      read:()=>readReminders(true),write:writeReminders,
      allowed:()=>!isQuitting&&!doNotDisturbEnabled,voiceAllowed:()=>!speechOutputMuted,
      notify:item=>new Notification({title:'NIVA · แจ้งเตือน',body:item.announcement}).show(),
      emit:item=>emitToRenderer('niva:reminder-fired',item),
      speak:item=>speak(item.announcement,{title:'NIVA Reminder',notify:false,interrupt:false,reminderId:item.id,deliveryId:item.deliveryId}),
    });
  }catch(error){writeVoiceDiagnostic({stage:'reminder.failed',detail:String(error.message)});}
}

function createReminder(payload) {
  return require('./reminder-policy').createStoredReminder(payload,{read:()=>readReminders(true),write:writeReminders});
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
    if (!Number.isFinite(Number(timestamp))) return;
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
  if (currentIndex < 0) throw new Error("ข้อมูลพยากรณ์ไม่มีช่วงเวลาปัจจุบันถึง 24 ชั่วโมงข้างหน้า");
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
  const hasRainData = Array.isArray(payload?.["past3hprecip-surface"]) && precipitation.some((value, index) =>
    value !== null && value !== "" && Number.isFinite(Number(value)) && timestamps[index] >= now && timestamps[index] <= horizon);
  const rainText = !hasRainData && !hasSevereRainWarning
    ? "รอบนี้ข้อมูลฝนไม่เพียงพอ ยังสรุปแนวโน้มฝนไม่ได้"
    : firstRain
    ? `แบบจำลองคาดว่าฝนจะเริ่ม${thaiForecastTime(firstRain.timestamp)} ระดับ${rainStrength}${forecastStepMinutes ? ` โดยข้อมูลแบ่งเป็นช่วง ${forecastStepMinutes} นาที` : ""}`
    : hasSevereRainWarning
      ? "ในช่วง 24 ชั่วโมงข้างหน้ามีความเสี่ยงฝน แต่เวลาเริ่มยังไม่ชัดเจน"
      : "ในช่วง 24 ชั่วโมงข้างหน้ายังไม่เห็นสัญญาณฝนชัดเจนจากแบบจำลอง ไม่ได้ยืนยันว่าจะไม่มีฝน";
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
    : "ถ้าจะเดินทาง ตรวจสภาพฟ้าจริงก่อนออกอีกครั้งนะคะ";
  const halfHourlyBucket = Math.floor(now / (30 * 60 * 1000));
  return {
    provider: "Windy Point Forecast", locationLabel, rainExpected: Boolean(firstRain) || hasSevereRainWarning,
    fetched_at: new Date(now).toISOString(),
    firstRainAt: firstRain?.timestamp || null, peakRain, peakGust, peakCape, severeCode,
    currentTemperature, minTemperature, maxTemperature, currentHumidity, currentPressure, currentClouds,
    cloudMotion, forecastStepMinutes,
    message: composeWeatherSpeech({
      updatedTime,
      location,
      conditions,
      temperature: currentTemperature,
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
    forecast.location = { latitude: location.latitude, longitude: location.longitude };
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
    nivaPresence.resetCamera();
    presenceAbsentSince = 0;
    presenceGreetingReady = false;
    presenceDepartureAnnounced = false;
    presenceObservedAt = 0;
    return { present: null, greetingReady: false };
  }
  const present = typeof payload === "object" ? Boolean(payload?.present) : Boolean(payload);
  nivaPresence.observeCamera(present, {
    source: "visible-camera-awareness",
    confidence: Number(payload?.confidence) || 0.85,
  });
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
      'set windowID to ""',
      'try',
      'set windowName to name of front window of frontProcess',
      'end try',
      'try',
      'set windowID to value of attribute "AXWindowNumber" of front window of frontProcess',
      'end try',
      'return appName & "|||" & windowName & "|||" & windowID',
      'end tell',
    ].join("\n");
    execFile("osascript", ["-e", script], { timeout: 1500 }, (error, stdout) => {
      if (error) return resolve({ available: false, permissionRequired: true });
      const [appName, windowTitle, windowId] = String(stdout || "").trim().split("|||");
      resolve({ available: true, appName: appName || "", windowTitle: windowTitle || "", windowId:Number(windowId)||undefined, observedAt: new Date().toISOString() });
    });
  });
  if (BROWSERS.has(frontmost.appName)) {
    const browser = frontmost.appName;
    try {
      frontmost.privateWindow = browser === "Safari" || (await new Promise((resolve, reject) => execFile("osascript", ["-e", `tell application ${JSON.stringify(browser)} to return mode of front window`], { timeout: 1500 }, (error, stdout) => error ? reject(error) : resolve(String(stdout).trim())))) !== "normal";
    } catch { frontmost.privateWindow = true; }
    const expression = browser === "Safari" ? "URL of current tab of front window" : "URL of active tab of front window";
    try { if (!frontmost.privateWindow) {
      frontmost.url = await new Promise((resolve, reject) => execFile("osascript", ["-e", `tell application ${JSON.stringify(browser)} to return ${expression}`], { timeout: 1500 }, (error, stdout) => error ? reject(error) : resolve(String(stdout || "").trim())));
    } } catch { /* Browser permission may not be granted; app/window metadata is still useful. */ }
  }
  if (!contextAwarenessEnabled || epoch !== contextAwarenessEpoch) return { available: false, disabled: true };
  const context = sanitizeForegroundContext(frontmost);
  if (context.available && !context.redacted) {
    context.projectEvidence = await require("./project-evidence").collectProjectEvidence({...context, observedUrl: frontmost.url}, (file, args) => new Promise((resolve, reject) => {
      execFile(file, args, { timeout: 1200, maxBuffer: 64 * 1024 }, (error, stdout) => error ? reject(error) : resolve(stdout));
    }), () => contextAwarenessEnabled && epoch === contextAwarenessEpoch);
  }
  if (!contextAwarenessEnabled || epoch !== contextAwarenessEpoch) return { available: false, disabled: true };
  if (context.available && !context.redacted && BROWSERS.has(context.appName)) {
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
  nivaPresence.observeForeground(context, { observedAt: now });
  const dateKey = new Date(now).toLocaleDateString("en-CA", { timeZone: "Asia/Bangkok" });
  const appName = String(context.appName || "");
  routineMemory.observe(appName, now);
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
  const [battery, snapshot] = await Promise.all([readBatteryState(), assistantSnapshot()]);
  const parts = [briefingText(snapshot)];
  if (battery.available) parts.push(`แบตเตอรี่ ${battery.percent} เปอร์เซ็นต์`);
  const text = parts.join(" ");
  await speak(text, { title: "NIVA Morning Briefing" });
  return { ok: true, text, snapshot };
}

function startAwarenessServices() {
  const {powerMonitor}=require('electron');
  const companion=new (require('./proactive-companion').ProactiveCompanion)({
    idleSeconds:()=>powerMonitor.getSystemIdleTime(),
    context:async()=>{
      const snapshot=await assistantSnapshot();
      return {
        today:snapshot.today,
        work:snapshot.work,
        habits:snapshot.habits?.frequentApps?.slice(0,3)||[],
        presence:snapshot.presence,
        limitations:snapshot.limitations,
      };
    },
    generate:async payload=>{
      const response=await fetch(`${backendUrl.replace(/\/$/,'')}/runtime/companion/message`,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload),signal:AbortSignal.timeout(9000)});
      return response.ok?(await response.json()).text:null;
    },
    // Proactive companionship belongs to the assistant process, not to the
    // window. Closing or hiding the chat must not silence a background NIVA.
    allowed:()=>backgroundAssistantEnabled&&!isQuitting&&Boolean(mainWindow&&!mainWindow.isDestroyed())&&presenceSnapshot().attention.canSpeak,
    speak:text=>speak(text,{title:'NIVA',interrupt:false}),
  });
  const companionTimer=setInterval(()=>void companion.poll().catch(()=>{}),60_000);
  companionTimer.unref();
  let secretaryPolling=false;
  const secretaryTimer=setInterval(async()=>{
    if(secretaryPolling||isQuitting||speechOutputMuted||nativeSpeechActivityCount>0)return;
    secretaryPolling=true;
    try{
      const response=await fetch(`${backendUrl.replace(/\/$/,'')}/runtime/secretary/reminder`,{signal:AbortSignal.timeout(5000)});
      const data=response.ok?await response.json():null;
      if(data?.text&&!speechOutputMuted&&!isQuitting)await speak(data.text,{title:'NIVA งานถึงกำหนด',interrupt:false});
    }catch{}finally{secretaryPolling=false;}
  },60_000);
  secretaryTimer.unref();
  // Let startup alerts finish before announcing the initial charging state.
  setTimeout(() => void pollBattery(), 8_000);
  pollReminders();
  batteryTimer = setInterval(() => void pollBattery(), BATTERY_POLL_MS);
  reminderTimer = setInterval(pollReminders, REMINDER_POLL_MS);
  void pollDesktopContext();
  desktopContextTimer = setInterval(() => void pollDesktopContext(), DESKTOP_CONTEXT_POLL_MS);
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
  tray.setTitle(backgroundAssistantEnabled ? " NIVA" : " NIVA off");
  tray.setToolTip(backgroundAssistantEnabled ? "NIVA is listening on this Mac" : "NIVA microphone is off");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "Open NIVA", click: showMainWindow },
    { label: "Start NIVA at Login", type: "checkbox", checked: openAtLoginEnabled,
      click: (item) => { openAtLoginEnabled=item.checked; saveDesktopPreferences(); void applyLoginStartup().finally(updateTrayMenu); } },
    ...(loginStartupWarning?[{label:loginStartupWarning,enabled:false}]:[]),
    { label: "Turn Display Off", click: () => void require('./display-control').controlDisplay('sleep') },
    { label: "Wake Display", click: () => void require('./display-control').controlDisplay('wake') },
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

async function applyLoginStartup() {
  // This locally assembled app uses Resources/app instead of app.asar, so
  // Electron may report isPackaged=false. Detect the bundled backend instead.
  const installedRelease = fs.existsSync(path.join(process.resourcesPath, "backend", "pyproject.toml"));
  if(process.platform!=='darwin'||!installedRelease)return;
  // A process started by this LaunchAgent must not boot out and replace the
  // job that owns it. Normal interactive launches still repair registration.
  if (process.argv.includes("--background")) return;
  try{
    // Use one deterministic mechanism for this locally signed build. Electron's
    // login-item readback can report enabled without registering an item.
    app.setLoginItemSettings({openAtLogin:false});
    const state=app.getLoginItemSettings();
    await configureLaunchAgent({ enabled: openAtLoginEnabled,
      executable: process.execPath, home: app.getPath("home"), uid: process.getuid() });
    loginStartupWarning=state.status==='requires-approval'?'Allow NIVA in System Settings > Login Items':'';
  }
  catch(error){loginStartupWarning='Login startup unavailable';console.warn('[niva:login-startup]',error.message);}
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
    if(!isBackendTarget(url,url))return false;
    const endpoint = requireCompatible ? "/health/build" : "/health";
    const response = await fetch(`${url.replace(/\/$/, "")}${endpoint}`, {
      signal: AbortSignal.timeout(2500),
    });
    if (!response.ok) return false;
    if (!requireCompatible) return true;
    const payload = await response.json();
    const cloudEnvironment=cloudTextEnvironment(readCloudTextProfile(cloudProfilePath));
    const cloudEnabled=cloudEnvironment.LOCAL_MODELS_ONLY==='false';
    if (!compatibleBackendBuild(payload, BACKEND_PROTOCOL_VERSION,cloudEnabled,primaryLocalModel,cloudEnvironment.DESKTOP_CLOUD_PROVIDER)) return false;
    const target = `${url.replace(/\/$/, "")}/runtime/models`;
    const authenticated = await fetch(target, {
      headers: backendHeaders(target, url, apiTokenPath),
      signal: AbortSignal.timeout(2500),
    });
    if (!authenticated.ok) return false;
    // Do not probe /runtime/model-roles during boot. That endpoint also checks
    // Ollama and optional speech runtimes, so an unavailable local model can
    // serialize the single backend worker and keep the desktop connection gate
    // open for minutes. The release protocol, cloud policy, model pins and
    // authenticated /runtime/models response already establish compatibility;
    // speech readiness remains visible after the window opens.
    return true;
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
  if (process.env.NIVA_BACKEND_URL) {
    try {
      const custom = new URL(backendUrl);
      if(custom.protocol!=="http:"||!["127.0.0.1","localhost","[::1]"].includes(custom.hostname)||custom.username||custom.password||custom.search||custom.hash||!['','/'].includes(custom.pathname))throw new Error('not-local');
      if(!await backendIsReady(backendUrl,true))throw new Error('incompatible');
      saveEditorConnection();
      return;
    } catch {
      // A stale development override must not strand the packaged app on the
      // connection gate. Fall back to the same bounded local discovery used
      // during normal startup.
      backendUrl='http://127.0.0.1:8000';
      backendStartupError="";
    }
  }

  if (await backendIsReady(backendUrl, true)) { saveEditorConnection(); return; }

  if (!fs.existsSync(backendDirectory)) {
    return;
  }

  let selectedPort = null;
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

  if (selectedPort === null) {
    backendStartupError = "All local backend ports 8000-8010 are in use";
    return;
  }
  backendStartupError = "";
  const logDirectory = app.getPath("userData");
  fs.mkdirSync(logDirectory, { recursive: true });
  const logFd = fs.openSync(path.join(logDirectory, "backend-startup.log"), "a", 0o600);
  const backendEnv = { ...process.env };
  backendEnv.LOCAL_MODELS_ONLY = "true";
  Object.assign(backendEnv,cloudTextEnvironment(readCloudTextProfile(cloudProfilePath)));
  backendEnv.NIVA_CLOUD_PROFILE_PATH=cloudProfilePath;
  backendEnv.OLLAMA_MODEL = primaryLocalModel;
  backendEnv.OLLAMA_FAST_MODEL = primaryLocalModel;
  backendEnv.OLLAMA_SMART_MODEL = primaryLocalModel;
  backendEnv.OLLAMA_CONTEXT_TOKENS = process.env.OLLAMA_CONTEXT_TOKENS || '4096';
  // Keep the text model warm only across a natural conversation turn, then
  // release it to preserve the low-memory background profile.
  backendEnv.OLLAMA_KEEP_ALIVE_SECONDS = process.env.OLLAMA_KEEP_ALIVE_SECONDS || '45';
  backendEnv.LLM_TIMEOUT_SECONDS = process.env.LLM_TIMEOUT_SECONDS || '30';
  backendEnv.OLLAMA_FIRST_TOKEN_TIMEOUT_SECONDS = process.env.OLLAMA_FIRST_TOKEN_TIMEOUT_SECONDS || '8';
  backendEnv.OLLAMA_COLD_FIRST_TOKEN_TIMEOUT_SECONDS = process.env.OLLAMA_COLD_FIRST_TOKEN_TIMEOUT_SECONDS || '18';
  backendEnv.MLX_ASR_IDLE_SECONDS = process.env.MLX_ASR_IDLE_SECONDS || '45';
  backendEnv.NIVA_STATE_DIRECTORY = path.join(app.getPath('userData'),'state');
  backendEnv.VOICE_LOCAL_ONLY = "true";
  try {
    const whisper = JSON.parse(fs.readFileSync(path.join(backendDirectory, 'local-whisper.json'), 'utf8'));
    if (whisper.enabled === true && [whisper.command, whisper.model].every(
      value => typeof value === 'string' && path.isAbsolute(value) && fs.statSync(value).isFile())) {
      fs.accessSync(whisper.command, fs.constants.X_OK);
      backendEnv.WHISPER_FALLBACK_ENABLED = 'true';
      backendEnv.WHISPER_CLI_COMMAND = whisper.command;
      backendEnv.WHISPER_MODEL_PATH = whisper.model;
      if (typeof whisper.vad_model === 'string' && path.isAbsolute(whisper.vad_model) && fs.existsSync(whisper.vad_model)) {
        backendEnv.WHISPER_VAD_MODEL_PATH = whisper.vad_model;
      }
    }
  } catch { /* Missing local assets never enable a remote transcription fallback. */ }
  try {
    const pair = JSON.parse(fs.readFileSync(path.join(backendDirectory, "local-dual-asr.json"), "utf8"));
    backendEnv.LOCAL_ASR_PAIR_ENABLED = String(pair.enabled === true &&
      [pair.primary_python, pair.primary_model, pair.review_python, pair.review_model]
        .every(value => typeof value === "string" && path.isAbsolute(value) && fs.existsSync(value)));
  } catch { backendEnv.LOCAL_ASR_PAIR_ENABLED = "false"; }
  try {
    const localVoice = JSON.parse(fs.readFileSync(path.join(backendDirectory, "local-voice.json"), "utf8"));
    if (localVoice.enabled === true && fs.existsSync(localVoice.python) && fs.existsSync(path.join(localVoice.model, "config.json"))) {
      backendEnv.MLX_ASR_ENABLED ??= "true";
      backendEnv.VOICE_LOCAL_ONLY = "true";
      backendEnv.MLX_ASR_PYTHON ??= localVoice.python;
      backendEnv.MLX_ASR_MODEL_PATH ??= localVoice.model;
    }
  } catch { /* Missing local assets must not enable a remote speech fallback. */ }
  const backendArgs = ["run", "--frozen", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", String(selectedPort), "--no-access-log"];
  if (process.env.NIVA_BACKEND_RELOAD === "1" && !app.isPackaged) {
    backendArgs.push("--reload", "--reload-dir", path.join(backendDirectory, "app"));
  }
  backendProcess = spawn(
    uvExecutable(),
    backendArgs,
    {
      cwd: backendDirectory,
      env: backendEnv,
      stdio: process.env.NIVA_DESKTOP_DEBUG === "1" ? "inherit" : ["ignore", logFd, logFd],
    },
  );
  fs.closeSync(logFd);
  backendProcess.once("error", () => {
    backendStartupError = "Cannot start backend. Install uv and check backend-startup.log in NIVA application data.";
    backendProcess = null;
  });

  backendProcess.once("exit", (code) => {
    if (code && !isQuitting) backendStartupError = "Backend startup failed. Check backend-startup.log in NIVA application data.";
    backendProcess = null;
    if (!isQuitting) setTimeout(() => void ensureBackendRunning(), 1000);
  });

  for (let attempt = 0; attempt < 40; attempt += 1) {
    if (backendStartupError) return;
    await new Promise((resolve) => setTimeout(resolve, 250));
    if (await backendIsReady(backendUrl, true)) {
      saveEditorConnection();
      return;
    }
  }
  if (!backendStartupError) {
    backendStartupError = "Backend did not become ready within the startup window. Check backend-startup.log in NIVA application data.";
  }
}

function ensureBackendRunning() {
  if (isQuitting) return Promise.resolve();
  if (!backendEnsurePromise) {
    backendEnsurePromise = ensureLocalBackend().finally(() => { backendEnsurePromise = null; });
  }
  return backendEnsurePromise;
}

function startBackendWatchdog() {
  if (backendWatchdogTimer) return;
  backendWatchdogTimer = setInterval(async () => {
    if (isQuitting) return;
    watchdogTicks += 1;
    const backendReady = await backendIsReady(backendUrl, true);
    componentHealth.backend = { ok: backendReady, failures: backendReady ? 0 : componentHealth.backend.failures + 1, checkedAt: Date.now() };
    backendHealthFailures = backendReady ? 0 : backendHealthFailures + 1;
    if (!backendReady && backendHealthFailures >= 2 && backendProcess && !backendProcess.killed) {
      // Recover only the owned backend process. The desktop window, microphone,
      // queue journal and browser session remain alive.
      backendProcess.kill("SIGTERM");
      backendHealthFailures = 0;
    }
    if (!backendReady) await ensureBackendRunning();
    if (backendReady && watchdogTicks % 4 === 0) {
      try {
        const target = `${backendUrl.replace(/\/$/, "")}/runtime/models/health`;
        const response = await fetch(target, { signal: AbortSignal.timeout(3500) });
        const value = response.ok ? await response.json() : null;
        componentHealth.model = { ok: Boolean(value?.ok), failures: value?.ok ? 0 : componentHealth.model.failures + 1,
          provider: value?.provider, model: value?.model, checkedAt: Date.now() };
      } catch {
        componentHealth.model = { ok: false, failures: componentHealth.model.failures + 1, checkedAt: Date.now() };
      }
    }
    if (mainWindow && !mainWindow.isDestroyed()) mainWindow.webContents.send("niva:component-health", componentHealth);
  }, 15_000);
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

  const startHidden = shouldStartHidden;
  shouldStartHidden = false;
  const win = new BrowserWindow({
    width: 1280,
    height: 860,
    minWidth: 960,
    minHeight: 680,
    title: "NIVA Local AI",
    backgroundColor: "#f5fbf7",
    titleBarStyle: "hiddenInset",
    show: !startHidden,
    trafficLightPosition: { x: 18, y: 20 },
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
      backgroundThrottling: false,
      autoplayPolicy: 'no-user-gesture-required',
    },
  });
  mainWindow = win;
  let recoveryTimer = null;
  let recoveryAttempts = 0;
  const recoverRenderer = () => {
    if (isQuitting || win.isDestroyed() || recoveryTimer || recoveryAttempts >= 3) return;
    recoveryAttempts += 1;
    recoveryTimer = setTimeout(() => {
      recoveryTimer = null;
      if (!isQuitting && !win.isDestroyed()) {
        loadDashboard(win).catch((error) => console.error("[niva:renderer] recovery failed", error));
      }
    }, recoveryAttempts * 1000);
  };
  win.on("unresponsive", recoverRenderer);
  win.on("responsive", () => {
    if (recoveryTimer) clearTimeout(recoveryTimer);
    recoveryTimer = null;
  });

  win.on("close", (event) => {
    if (process.platform === "darwin" && !isQuitting) {
      event.preventDefault();
      win.hide();
    }
  });

  win.on("closed", () => {
    if (recoveryTimer) clearTimeout(recoveryTimer);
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
    recoverRenderer();
  });

  await loadDashboard(win);
  return win;
}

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
        error: backendStartupError || (error instanceof Error ? error.message : "Backend unavailable"),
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
    nivaPresence.noteInteraction(payload?.source === "voice" ? "voice" : "chat");
    const presenceTaskId = randomUUID();
    nivaPresence.observeTask({ id: presenceTaskId, status: "running", title: command });
    try {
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

      if (!response.ok) throw new Error(`NIVA backend returned ${response.status}`);
      const result = await response.json();
      nivaPresence.observeTask({ id: presenceTaskId, status: "completed", title: command });
      return result;
    } catch (error) {
      nivaPresence.observeTask({ id: presenceTaskId, status: "failed", title: command });
      throw error;
    }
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
    const {standalone,readOnly,needsTarget} = browserActionPolicy(payload?.type);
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
    if (payload?.type === "browser.presentation_step" && !run.target) {
      run.target = await browserTarget("Google Chrome");
    }
    const receipt = createHash("sha256").update(JSON.stringify(payload)).digest("hex");
    if (!readOnly && run.receipts.has(receipt)) throw new Error("Repeated browser effect blocked; inspect state before retrying");
    if (!readOnly) {
      claimDesktopEffect({ runId, type: payload.type, input: payload.input || {} });
      run.receipts.add(receipt);
    }
    const target = run.ownedTarget || payload.input?.expectedTarget;
    if (needsTarget && !target) throw new Error("No pinned browser target; focus the intended tab and submit again");
    if (target && (needsTarget || payload.type === "browser.inspect_context")) {
      const current = await browserTarget(target.browserApp);
      if (JSON.stringify(current) !== JSON.stringify(target)) throw new Error("Browser target changed; submit again");
      run.target = current;
    }
    try {
      const result = await browserRunContext.run(run, () => executeBrowserAction(payload));
      componentHealth.browser = { ok: result?.ok !== false, failures: result?.ok === false ? componentHealth.browser.failures + 1 : 0, checkedAt: Date.now() };
      return result;
    } catch (error) {
      componentHealth.browser = { ok: false, failures: componentHealth.browser.failures + 1, checkedAt: Date.now(),
        message: String(error?.message || error).slice(0, 300) };
      throw error;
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
  ipcMain.handle("niva:context-permission-status", () => contextPermissionSnapshot({
    platform: process.platform,
    systemPreferences,
    enabled: contextAwarenessEnabled,
    setupComplete: contextSetupComplete,
  }));
  ipcMain.handle("niva:open-context-permission", async (_event, kind) => {
    const url = contextSettingsLink(kind);
    if (!url || process.platform !== "darwin") return { ok: false };
    await shell.openExternal(url);
    return { ok: true };
  });
  ipcMain.handle("niva:complete-context-setup", () => {
    contextSetupComplete = true;
    contextAwarenessEnabled = true;
    contextAwarenessEpoch += 1;
    saveDesktopPreferences();
    void pollDesktopContext();
    return contextPermissionSnapshot({ platform: process.platform, systemPreferences, enabled: true, setupComplete: true });
  });

  ipcMain.handle("niva:confirm-microphone-disable", confirmMicrophoneDisable);

  ipcMain.handle("niva:set-background-assistant", (_event, enabled) => {
    return setBackgroundAssistantState(enabled);
  });

  ipcMain.handle("niva:speak", async (_event, payload) => {
    const options = { ...(payload || {}), title: payload?.title || "NIVA Voice" };
    return speak(payload?.text, options);
  });
  ipcMain.handle("niva:naturalize-speech", (_event, text) => compactSpeechText(String(text || "").slice(0, 3000)).slice(0,3000));
  ipcMain.handle("niva:speak-local", (_event, text) => {
    if (speechOutputMuted || doNotDisturbEnabled) return {ok:false,skipped:true};
    return localSpeechOutput.speak(text);
  });
  ipcMain.handle('niva:render-speech',(_event,text)=>{
    if(speechOutputMuted||doNotDisturbEnabled)return {ok:false,cancelled:true};
    return speechRenderer.render(text);
  });
  ipcMain.handle('niva:startup-greeting',async(event,payload)=>{
    if(process.platform!=='darwin'||!app.isPackaged||isQuitting||!mainWindow||event.sender!==mainWindow.webContents||event.senderFrame!==event.sender.mainFrame)return {ok:false,reason:'unavailable'};
    const {bootIdentifier,claimStartupGreeting}=require('./startup-greeting');
    if(payload?.busy!==false)return {ok:false,reason:'busy'};
    const raw=await new Promise(resolve=>execFile('/usr/sbin/sysctl',['-n','kern.boottime'],{timeout:2000,maxBuffer:2048},(error,stdout)=>resolve(error?'':stdout)));
    const allowed=payload?.enabled===true&&payload?.busy===false&&!speechOutputMuted&&!doNotDisturbEnabled&&!isQuitting;
    return claimStartupGreeting(path.join(app.getPath('userData'),'startup-greetings'),bootIdentifier(raw),allowed);
  });
  ipcMain.handle('niva:settle-startup-greeting',async(event,payload)=>{
    if(process.platform!=='darwin'||!app.isPackaged||!mainWindow||event.sender!==mainWindow.webContents||event.senderFrame!==event.sender.mainFrame||!['started','not-started'].includes(payload?.status))return {ok:false};
    const {bootIdentifier,settleStartupGreeting}=require('./startup-greeting');
    const raw=await new Promise(resolve=>execFile('/usr/sbin/sysctl',['-n','kern.boottime'],{timeout:2000,maxBuffer:2048},(error,stdout)=>resolve(error?'':stdout)));
    return settleStartupGreeting(path.join(app.getPath('userData'),'startup-greetings'),bootIdentifier(raw),payload?.lease,payload.status==='started');
  });
  ipcMain.handle("niva:undo-volume", async (_event, scope) => volumeUndo.undo(String(scope).slice(0,150),
    async () => Number(await runAppleScript("return output volume of (get volume settings)")),
    async value => runAppleScript(`set volume output volume ${value}`)));
  ipcMain.handle("niva:display-control", (_event, action) => require('./display-control').controlDisplay(action));
  ipcMain.handle("niva:notify-task", (_event, text) => {
    if (doNotDisturbEnabled) return {ok:false};
    new Notification({title:"NIVA · ผลงาน",body:String(text).slice(0,500)}).show();return {ok:true};
  });
  ipcMain.handle("niva:inspect-two-tabs", async () => {
    const epoch=contextAwarenessEpoch;
    return require("./two-tabs").inspectTwoTabs(runAppleScript,()=>contextAwarenessEnabled&&epoch===contextAwarenessEpoch);
  });
  ipcMain.handle("niva:set-speech-muted", (_event, muted) => setSpeechOutputMuted(muted));
  ipcMain.handle("niva:stop-speaking", () => stopSpeaking());
  ipcMain.handle("niva:voice-diagnostic", (_event, payload) => writeVoiceDiagnostic(payload));

  ipcMain.handle("niva:battery-status", () => readBatteryState());
  ipcMain.handle("niva:system-temperature", () => readSystemTemperature());
  ipcMain.handle("niva:suppress-full-charge-nag", () => suppressFullChargeNag());
  ipcMain.handle("niva:set-low-power-mode", (_event, enabled) => setLowPowerMode(enabled));
  ipcMain.handle("niva:list-reminders", () => readReminders(true));
  ipcMain.handle("niva:ack-reminder-speech", (_event,payload) => {
    const items=readReminders(true);
    const updated=require('./reminder-policy').acknowledgeReminder(items,String(payload?.id||''),String(payload?.deliveryId||''),payload?.spoken===true);
    if(updated)writeReminders(items);
    return {ok:updated};
  });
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
  ipcMain.handle("niva:presence-status", () => presenceSnapshot());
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
  ipcMain.handle("niva:document-context", async (_event, appName) => {
    if (process.platform !== "darwin") return { available: false, error: "ตัวเชื่อมนี้รองรับ macOS" };
    const epoch = contextAwarenessEpoch;
    return require("./document-context").inspectDocumentContext((script) => new Promise((resolve, reject) => {
      execFile("osascript", ["-e", script], { timeout: 3000, maxBuffer: 64 * 1024 }, (error, stdout) => error ? reject(error) : resolve(stdout));
    }), appName, () => contextAwarenessEnabled && epoch === contextAwarenessEpoch);
  });
  ipcMain.handle("niva:context-inventory", async (_event,query) => {
    if (process.platform !== "darwin") return { available: false, limitations: ["Platform inventory is not implemented."] };
    const epoch = contextAwarenessEpoch;
    return collectContextInventory((script) => new Promise((resolve, reject) => {
      execFile("osascript", ["-e", script], { timeout: 2000, maxBuffer: 256 * 1024 }, (error, stdout) => error ? reject(error) : resolve(stdout));
    }), () => contextAwarenessEnabled && epoch === contextAwarenessEpoch,
      query&&['apps','tabs'].includes(query.kind)?{kind:query.kind,browser:['Google Chrome','Microsoft Edge','Brave Browser','Safari','Firefox'].includes(query.browser)?query.browser:undefined}:{});
  });
  ipcMain.handle("niva:voice-media-duck", () => voiceMediaDuck.begin());
  ipcMain.handle("niva:voice-media-restore", (_event, lease) => typeof lease === "string" ? voiceMediaDuck.end(lease) : {ok:false});
  ipcMain.handle("niva:context-awareness", (_event, enabled) => {
    contextAwarenessEpoch += 1;
    contextAwarenessEnabled = enabled === true;
    lastOwnerContext = null;
    lastDesktopContext = "";
    if (contextAwarenessEnabled) void pollDesktopContext();
    saveDesktopPreferences();
    return { enabled: contextAwarenessEnabled };
  });
  ipcMain.handle("niva:routine-status", () => completeRoutineStatus());
  ipcMain.handle("niva:routine-memory-clear", async () => {
    const local = routineMemory.clear();
    try {
      await fetch(`${backendUrl.replace(/\/$/, "")}/os/activity/routine`, {
        method: "DELETE",
        signal: AbortSignal.timeout(3000),
      });
    } catch { /* Local deletion still succeeds while the backend is restarting. */ }
    return local;
  });
  ipcMain.handle("niva:assistant-snapshot", () => assistantSnapshot());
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
  session.defaultSession.webRequest.onBeforeSendHeaders((details, callback) => {
    const headers = details.webContentsId === mainWindow?.webContents.id
      ? backendHeaders(details.url, backendUrl, apiTokenPath, details.requestHeaders)
      : details.requestHeaders;
    callback({ requestHeaders: headers });
  });
  session.defaultSession.webRequest.onHeadersReceived((details, callback) => {
    const headers = { ...details.responseHeaders };
    if (details.url.startsWith("file://") || details.url.startsWith("http://127.0.0.1") || details.url.startsWith("http://localhost")) {
      headers["Content-Security-Policy"] = [
        `default-src 'self'; script-src 'self' 'unsafe-inline' https://api.longdo.com; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://tilecache.rainviewer.com https://tile.openstreetmap.org https://*.longdo.com; media-src 'self' blob:; connect-src 'self' ${new URL(backendUrl).origin} https://api.rainviewer.com https://*.longdo.com; font-src 'self' data:; frame-src 'self' about:; object-src 'none'; base-uri 'self'; frame-ancestors 'none'`,
      ];
    }
    callback({ responseHeaders: headers });
  });

  await ensureBackendRunning();
  startBackendWatchdog();
  // Keep the assistant and its local backend alive when the window is hidden
  // or the display is off. This intentionally does not prevent Mac system sleep.
  setBackgroundAssistantState(backgroundAssistantEnabled);
  await applyLoginStartup();
  createTray();
  await createWindow();
  startAwarenessServices();

  globalShortcut.register("CommandOrControl+Shift+Space", showMainWindow);

  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) {
      createWindow();
    } else showMainWindow();
  });
});

app.on("window-all-closed", () => {
  if (process.platform !== "darwin") {
    app.quit();
  }
});

let voiceMediaQuitReady = false;
app.on("before-quit", (event) => {
  speechRenderer.stop();
  isQuitting = true;
  if (!voiceMediaQuitReady) {
    event.preventDefault();
    void Promise.race([voiceMediaDuck.close(), new Promise(resolve => setTimeout(resolve, 3000))])
      .catch(() => {}).finally(() => { voiceMediaQuitReady = true; app.quit(); });
    return;
  }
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
  if (backendWatchdogTimer) clearInterval(backendWatchdogTimer);
});
