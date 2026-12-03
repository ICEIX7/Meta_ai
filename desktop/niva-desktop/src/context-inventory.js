const { sanitizeForegroundContext } = require('./foreground-context');
const SENSITIVE = /password|1password|bitwarden|keychain|otp|authenticator|รหัสผ่าน|รหัสยืนยัน/i;
const CHROMIUM = ['Google Chrome', 'Microsoft Edge', 'Brave Browser'];

async function collectContextInventory(run, enabled = () => true, scope = {}) {
  if (!enabled()) return { available: false, disabled: true };
  const observedAt = new Date().toISOString();
  const applications = [], tabs = [], limitations = [];
  let appInventoryRead = false;
  let applicationsComplete = false;
  const tabsComplete = [];
  try {
    const names = await run('tell application "System Events" to return name of every application process whose background only is false');
    appInventoryRead = true;
    const allNames = String(names).split(',').map(value => value.trim()).filter(Boolean);
    applicationsComplete=allNames.length<=80;
    if (allNames.length > 80) limitations.push('App inventory truncated to 80 applications.');
    for (const name of allNames.slice(0, 80)) {
      if (!SENSITIVE.test(name)) applications.push({ appName: name, contentLevel: 'app_metadata_only' });
    }
  } catch { limitations.push('App inventory requires macOS Automation/Accessibility permission.'); }
  if (!enabled()) return { available: false, disabled: true };
  // One bounded OS request avoids a separate permission/timeout round trip per app.
  if(scope.kind!=='apps'&&scope.kind!=='tabs')try {
    const raw = await run(`tell application "System Events"
set rows to ""
repeat with p in (application processes whose background only is false)
set appName to name of p
try
set appWindows to windows of p
repeat with w in appWindows
set windowID to ""
try
set windowID to value of attribute "AXWindowNumber" of w
end try
set rows to rows & appName & (ASCII character 31) & (name of w) & (ASCII character 31) & windowID & linefeed
end repeat
set rows to rows & appName & (ASCII character 31) & "__NIVA_WINDOWS_COMPLETE__" & linefeed
end try
end repeat
return rows
end tell`);
    for (const app of applications) {
      app.windows = [];
      app.windowsComplete = false;
      let incomplete=false;
      app.contentLevel = 'app_metadata_only';
      if (CHROMIUM.includes(app.appName) || app.appName === 'Safari') continue;
      for (const row of String(raw).split('\n').slice(0, 400)) {
        const [name, title, rawId] = row.split('\x1f');
        if(name===app.appName&&title==='__NIVA_WINDOWS_COMPLETE__'){
          app.windowsComplete=String(raw).split('\n').length<=400;continue;
        }
        if (name !== app.appName || !title) continue;
        if(SENSITIVE.test(title)){incomplete=true;continue;}
        const safe = sanitizeForegroundContext({ available: true, appName: name, windowTitle: title, observedAt });
        if (!safe.redacted && app.windows.length < 20) app.windows.push({ title: safe.windowTitle, observedAt, ...(Number(rawId)>0?{windowId:Number(rawId)}:{}) });
        else incomplete=true;
      }
      if(incomplete)app.windowsComplete=false;
      if (app.windows.length) app.contentLevel = 'window_metadata_only';
    }
  } catch { limitations.push('Window metadata unavailable: check Accessibility permission.'); }
  for (const browser of CHROMIUM.filter(name => scope.kind!=='apps'&&(!scope.browser||name===scope.browser)&&applications.some(app => app.appName === name))) {
    if (!enabled()) return { available: false, disabled: true };
    try {
      const script = `tell application ${JSON.stringify(browser)}
set rows to ""
repeat with w in windows
if mode of w is "normal" then
repeat with t in tabs of w
set rows to rows & (title of t) & (ASCII character 31) & (URL of t) & (ASCII character 31) & (id of w) & (ASCII character 31) & (id of t) & linefeed
end repeat
end if
end repeat
return rows
end tell`;
      const raw = await run(script);
      const lines = String(raw).split('\n');
      if(lines.filter(Boolean).length<=200)tabsComplete.push(browser);
      if (lines.filter(Boolean).length > 200) limitations.push(`${browser}: tab inventory truncated to 200 tabs.`);
      for (const line of lines.slice(0, 200)) {
        const [windowTitle, url, windowId, tabId] = line.split('\x1f');
        if (!url || SENSITIVE.test(windowTitle)) continue;
        const safe = sanitizeForegroundContext({ available: true, appName: browser, windowTitle, url, observedAt });
        if (safe.redacted || !safe.activeBrowserTab) continue;
        tabs.push({ browser, title: safe.windowTitle, url: safe.activeBrowserTab.url,
          domain: safe.activeBrowserTab.domain, contentLevel: 'tab_metadata_only', observedAt,
          ...(Number(windowId)>0&&Number(tabId)>0?{windowId:Number(windowId),tabId:Number(tabId)}:{}) });
      }
    } catch { limitations.push(`${browser}: tab inventory unavailable; no private-window fallback attempted.`); }
  }
  if (applications.some(app => app.appName === 'Safari')) limitations.push('Safari tab enumeration disabled until private-window exclusion can be verified.');
  for (const app of applications.filter(app => /firefox|opera|vivaldi|^arc$/i.test(app.appName))) {
    limitations.push(`${app.appName}: tab connector unavailable; only application/window metadata is collected.`);
  }
  limitations.push('Window titles and tab metadata do not contain document bodies, unsaved code or protected media. Content requires the relevant editor/browser connector.');
  if (!enabled()) return { available: false, disabled: true };
  return { available: appInventoryRead, applicationsComplete, tabsComplete, observedAt, applications, tabs, limitations,
    source: 'local_metadata_inventory', permissions: 'read_only_no_write_authority' };
}

module.exports = { collectContextInventory };
