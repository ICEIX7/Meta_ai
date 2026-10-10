const { test } = require("node:test");
const assert = require("node:assert/strict");
const { sanitizeForegroundContext } = require("./foreground-context");

test("owner tabs expose origin, never query/path/fragment", () => {
  const result = sanitizeForegroundContext({ available: true, appName: "Google Chrome", windowTitle: "Documentation", url: "https://example.com/private/key?token=secret#secret" });
  assert.equal(result.activeBrowserTab.url, "https://example.com");
  assert.equal(JSON.stringify(result).includes("secret"), false);
});
test("sensitive titles and pages are suppressed", () => {
  const result = sanitizeForegroundContext({ available: true, appName: "Safari", windowTitle: "Login", url: "https://example.com/login" });
  assert.equal(result.redacted, true);
  assert.equal(result.windowTitle, undefined);
  assert.equal(result.activeBrowserTab, undefined);
});
test("internal tabs and credential URLs are not exposed", () => {
  for (const url of ["chrome://settings", "https://user:pass@example.com", "not a URL"]) {
    assert.equal(sanitizeForegroundContext({ available: true, appName: "Google Chrome", windowTitle: "Tab", url }).activeBrowserTab, undefined);
  }
});
