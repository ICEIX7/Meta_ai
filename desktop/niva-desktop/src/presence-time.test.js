const test = require("node:test");
const assert = require("node:assert/strict");
const { presenceDurationLabel } = require("./presence-time");

test("absence duration keeps measured seconds without rounding up minutes", () => {
  assert.equal(presenceDurationLabel(59000), "59 วินาที");
  assert.equal(presenceDurationLabel(119999), "1 นาที 59 วินาที");
  assert.equal(presenceDurationLabel(3661000), "1 ชั่วโมง 1 นาที 1 วินาที");
});
test("invalid and negative durations cannot become fabricated absence", () => {
  for (const value of [-1, NaN, Infinity, undefined]) assert.equal(presenceDurationLabel(value), "0 วินาที");
});
