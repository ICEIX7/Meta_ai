const test = require("node:test");
const assert = require("node:assert/strict");
const { thaiMovementDirection, cloudMotionFromWind } = require("./weather-motion");

test("converts wind vector into cloud destination direction", () => {
  assert.equal(thaiMovementDirection(5, 0).direction, "ทิศตะวันออก");
  assert.equal(thaiMovementDirection(0, -5).direction, "ทิศใต้");
  assert.equal(thaiMovementDirection(5, 5).direction, "ทิศตะวันออกเฉียงเหนือ");
});

test("uses wind at the altitude of the dominant cloud layer", () => {
  const motion = cloudMotionFromWind({
    "lclouds-surface": [20],
    "mclouds-surface": [80],
    "hclouds-surface": [30],
    "wind_u-700h": [-4],
    "wind_v-700h": [0],
  }, 0);
  assert.equal(motion.layer, "เมฆระดับกลาง");
  assert.equal(motion.level, "700h");
  assert.equal(motion.direction, "ทิศตะวันตก");
});

test("falls back to surface wind when an upper-air vector is unavailable", () => {
  const motion = cloudMotionFromWind({
    "lclouds-surface": [90],
    "mclouds-surface": [20],
    "hclouds-surface": [10],
    "wind_u-surface": [0],
    "wind_v-surface": [3],
  }, 0);
  assert.equal(motion.level, "surface");
  assert.equal(motion.direction, "ทิศเหนือ");
});
