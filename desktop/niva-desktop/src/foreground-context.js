const BROWSERS = new Set(["Google Chrome", "Microsoft Edge", "Brave Browser", "Safari"]);

function sanitizeForegroundContext(raw) {
  if (!raw?.available) return { available: false };
  const appName = String(raw.appName || "").slice(0, 100);
  const windowTitle = String(raw.windowTitle || "").replace(/[\r\n]/g, " ").slice(0, 240);
  const observedAt = raw.observedAt || new Date().toISOString();
  if (raw.privateWindow || /1password|bitwarden|keychain|authenticator/i.test(appName)) return { available: true, appName, observedAt, redacted: true };
  const sensitive = /password|sign.?in|log.?in|banking|checkout|รหัสผ่าน|เข้าสู่ระบบ|ชำระเงิน/i;
  if (sensitive.test(windowTitle)) return { available: true, appName, observedAt, redacted: true };
  let activeBrowserTab;
  if (BROWSERS.has(appName) && raw.url) {
    try {
      const url = new URL(raw.url);
      if (["http:", "https:"].includes(url.protocol) && !url.username && !url.password && !sensitive.test(url.hostname + url.pathname)) {
        // Only origin is captured passively: paths, queries and fragments can contain secrets.
        activeBrowserTab = { url: url.origin, domain: url.hostname, title: windowTitle, source: "foreground-owner-tab" };
      }
    } catch { /* Invalid/internal URLs are not exposed. */ }
  }
  const windowId=Number(raw.windowId);
  return { available: true, appName, windowTitle, observedAt, ...(Number.isInteger(windowId)&&windowId>0?{windowId}:{}), ...(activeBrowserTab ? { activeBrowserTab } : {}) };
}

module.exports = { BROWSERS, sanitizeForegroundContext };
