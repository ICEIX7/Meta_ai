const test = require("node:test");
const assert = require("node:assert/strict");
const { launchAgentPath, plist } = require("./login-startup");

test("login launch agent uses the exact packaged executable and escapes XML", () => {
  const value = plist('/Users/Ice & Niva/NIVA.app/Contents/MacOS/NIVA');
  assert.match(value, /Ice &amp; Niva/);
  assert.match(value, /<key>RunAtLoad<\/key><true\/>/);
  assert.match(value, /<string>--background<\/string>/);
  assert.match(value, /<key>KeepAlive<\/key><dict><key>SuccessfulExit<\/key><false\/><\/dict>/);
  assert.match(value, /<key>ThrottleInterval<\/key><integer>10<\/integer>/);
  assert.equal(launchAgentPath("/Users/ice"), "/Users/ice/Library/LaunchAgents/local.niva.desktop.plist");
});
