const test = require("node:test");
const assert = require("node:assert/strict");
const { contextPermissionSnapshot, contextSettingsLink } = require("./context-permissions");

test("reports macOS context permissions without prompting", () => {
  const calls = [];
  const snapshot = contextPermissionSnapshot({
    platform: "darwin", enabled: true, setupComplete: false,
    systemPreferences: {
      isTrustedAccessibilityClient(prompt) { calls.push(prompt); return true; },
      getMediaAccessStatus(kind) { return kind === "screen" ? "denied" : "granted"; },
    },
  });
  assert.equal(snapshot.permissions.accessibility, "granted");
  assert.equal(snapshot.permissions.screen, "denied");
  assert.deepEqual(calls, [false]);
  assert.ok(snapshot.protectedContext.some((item) => item.includes(".env")));
});

test("only returns allowlisted System Settings links", () => {
  assert.match(contextSettingsLink("accessibility"), /^x-apple-systempreferences:|^x-apple\.systempreferences:/);
  assert.equal(contextSettingsLink("https://evil.example"), "");
  assert.equal(contextSettingsLink("../../camera"), "");
});
