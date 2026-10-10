const test = require("node:test");
const assert = require("node:assert/strict");

const { activateChromeTabScript } = require("./chrome-tab-script");

test("activates a Chrome tab by scanning stable tab ids", () => {
  const script = activateChromeTabScript("musicWindow", "musicTab");
  assert.match(script, /repeat with candidateIndex/);
  assert.match(script, /id of tab candidateIndex of musicWindow/);
  assert.match(script, /set active tab index of musicWindow to targetTabIndex/);
  assert.doesNotMatch(script, /index of musicTab/);
});
