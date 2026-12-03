import test from 'node:test';
import assert from 'node:assert/strict';
import { latestRadar, radarHistory, radarTile, radarViewport, trafficDocument } from '../lib/live-environment.ts';
const now = 1800000000000;
test('selects latest observed frame, excludes future frames and reports stale frames', () => {
  const result = latestRadar({ host: 'https://tilecache.rainviewer.com', radar: { past: [
    { time: now / 1000 - 2000, path: '/v2/radar/1799998000' },
    { time: now / 1000 + 900, path: '/v2/radar/1800000900' },
  ] } }, now);
  assert.equal(result.time, now / 1000 - 2000);
  assert.equal(result.stale, true);
});
test('rejects arbitrary image hosts and unsafe frame paths', () => {
  assert.throws(() => latestRadar({ host: 'https://attacker.test', radar: { past: [] } }));
  assert.throws(() => latestRadar({ host: 'https://tilecache.rainviewer.com', radar: { past: [{ time: now / 1000, path: '/../../secret' }] } }, now));
});
test('accepts actual provider opaque hexadecimal frame identifiers', () => {
  const result = latestRadar({host:'https://tilecache.rainviewer.com', radar:{past:[{time:now / 1000, path:'/v2/radar/07e17464c89d'}]}}, now);
  assert.equal(result.path, '/v2/radar/07e17464c89d');
});
test('tiles are bounded and invalid coordinates rejected', () => {
  const tile = radarTile(13.7563, 100.5018);
  assert.equal(tile.z, 7);
  assert.ok(tile.x >= 0 && tile.x < 128 && tile.y >= 0 && tile.y < 128);
  assert.throws(() => radarTile(NaN, 100));
});
test('traffic SDK uses real layers and safely encodes the public key', () => {
  const html = trafficDocument('"><script>bad()</script>', {kind: 'traffic', latitude: 13, longitude: 100, locationLabel: 'test'});
  assert.equal(html.includes('<script>bad()'), false);
  assert.ok(html.includes('longdo.Layers.TRAFFIC'));
  assert.ok(html.includes('longdo.Overlays.cameras'));
});

test('Bangkok coordinates are centered instead of showing only their containing tile', () => {
  const latitude = 13.7563, longitude = 100.5018;
  const tiles = radarViewport(latitude, longitude);
  assert.equal(tiles.length, 9);
  const center = tiles[4];
  const x = (longitude + 180) / 360 * 128 * 256;
  const y = (1 - Math.asinh(Math.tan(latitude * Math.PI / 180)) / Math.PI) / 2 * 128 * 256;
  assert.ok(Math.abs(center.left + (x - center.x * 256) / 512 * 100 - 50) < .0001);
  assert.ok(Math.abs(center.top + (y - center.y * 256) / 512 * 100 - 50) < .0001);
});

test('Thailand view includes northern and southern bounds and caps provider zoom', () => {
  const tiles = radarViewport(13, 101, 5);
  assert.equal(tiles[4].z, 5);
  const pixelY = lat => (1 - Math.asinh(Math.tan(lat * Math.PI / 180)) / Math.PI) / 2 * 32 * 256;
  for (const latitude of [5.6, 20.5]) assert.ok(Math.abs(pixelY(latitude) - pixelY(13)) < 256);
  assert.equal(radarTile(13, 100, 20).z, 7);
});

test('animation uses only the last four unique valid observed frames in time order', () => {
  const past = Array.from({ length: 6 }, (_, i) => ({ time: now / 1000 - (6 - i) * 600, path: `/v2/radar/abc${i}` }));
  const frames = radarHistory({ host: 'https://tilecache.rainviewer.com', radar: { past: [
    ...past, past[5], { time: now / 1000 + 900, path: '/v2/radar/fff' }, { time: now / 1000, path: '/bad' }
  ] } }, now);
  assert.equal(frames.length, 4);
  assert.equal(frames[0].path, '/v2/radar/abc2');
  assert.equal(frames[3].path, '/v2/radar/abc5');
});
