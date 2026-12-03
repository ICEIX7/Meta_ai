const test = require("node:test");
const assert = require("node:assert/strict");
const { createHash } = require("node:crypto");
const { ownedBrowserTarget } = require("./browser-owned-target");

test("navigation owns the opened tab instead of the later foreground tab", () => {
  const target = ownedBrowserTarget("Google Chrome", { windowId: 41, tabId: 82 }, "https://www.youtube.com/watch?v=abcdefghijk");
  assert.deepEqual(target, {
    browserApp: "Google Chrome",
    windowId: 41,
    tabId: 82,
    urlDigest: createHash("sha256").update("https://www.youtube.com/watch?v=abcdefghijk").digest("hex"),
  });
  assert.equal(target.rawURL, "https://www.youtube.com/watch?v=abcdefghijk");
});
