import test from "node:test";
import assert from "node:assert/strict";
import { constrainImage, zoomImage, initialImageTransform } from "../lib/image-viewport.ts";

test("image zoom is limited to 100–400 percent without requesting higher-resolution radar", () => {
  assert.equal(zoomImage(initialImageTransform, 10).scale, 4);
  assert.deepEqual(zoomImage({ scale: 2, x: .2, y: -.2 }, .5), initialImageTransform);
});

test("panning cannot expose blank space beyond the original image", () => {
  assert.deepEqual(constrainImage({ scale: 2, x: 5, y: -5 }), { scale: 2, x: .5, y: -.5 });
  assert.deepEqual(constrainImage({ scale: 1, x: 10, y: -10 }), initialImageTransform);
});

test("zoom keeps the image point under the gesture anchor in place", () => {
  const anchor = { x: .2, y: -.1 };
  const result = zoomImage(initialImageTransform, 2, anchor);
  assert.equal(result.x + anchor.x * result.scale, anchor.x);
  assert.equal(result.y + anchor.y * result.scale, anchor.y);
});

test("malformed transforms never produce NaN or infinite image styles", () => {
  assert.deepEqual(constrainImage({ scale: NaN, x: Infinity, y: NaN }), initialImageTransform);
  const result = zoomImage({ scale: 0, x: 0, y: 0 }, 2);
  assert.ok(Number.isFinite(result.x) && Number.isFinite(result.y));
});
