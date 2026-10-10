const test = require("node:test");
const assert = require("node:assert/strict");

const {
  buildSelectFirstResultScript,
  parseResult,
  startYouTubePlayback,
} = require("./youtube-autoplay");

test("selection script navigates to a clean autoplay watch URL", () => {
  const script = buildSelectFirstResultScript({ query: "ชื่นใจ", randomizeTop: false });
  assert.match(script, /ytd-video-renderer/);
  assert.match(script, /searchParams\.set\('autoplay', '1'\)/);
  assert.match(script, /ชื่นใจ/);
});

test("parseResult treats malformed browser output as a failed attempt", () => {
  assert.deepEqual(parseResult("not-json"), { ok: false });
});

test("autoplay retries search loading and verifies actual playback", async () => {
  const outputs = [
    { ok: false, stage: "search-loading" },
    { ok: true, stage: "navigating", title: "ชื่นใจ" },
    { ok: false, stage: "player-loading" },
    { ok: true, stage: "playing" },
  ];
  let calls = 0;
  const result = await startYouTubePlayback({
    execute: async () => JSON.stringify(outputs[calls++]),
    input: { query: "ชื่นใจ" },
    searchResults: true,
    wait: async () => {},
  });

  assert.equal(result.ok, true);
  assert.equal(result.selectedTitle, "ชื่นใจ");
  assert.equal(calls, 4);
});

test("autoplay reports failure instead of claiming a search page is playing", async () => {
  const result = await startYouTubePlayback({
    execute: async () => JSON.stringify({ ok: false, stage: "search-loading" }),
    input: { query: "ชื่นใจ" },
    searchResults: true,
    wait: async () => {},
  });

  assert.equal(result.ok, false);
  assert.equal(result.stage, "search-timeout");
});
