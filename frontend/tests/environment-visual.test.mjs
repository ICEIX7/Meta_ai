import test from 'node:test';
import assert from 'node:assert/strict';
import { environmentVisual } from '../lib/environment-visual.ts';

test('failed feeds never generate a reassuring image', () => {
  assert.equal(environmentVisual({ available: false, events: [] }), undefined);
});
test('traffic uses actual event categories and a fixed trusted map link', () => {
  const result = environmentVisual({ events: [{ title: 'ถนน A', category: 'flood' }], map_url: 'javascript:alert(1)' });
  assert.deepEqual(result.rows, ['น้ำท่วม: ถนน A']);
  assert.equal(result.link, 'https://traffic.longdo.com/main/');
});
test('forecast preserves timestamps and missing values without inventing measurements', () => {
  const result = environmentVisual({ hourly: { time: ['2026-10-11T14:00'], temperature_2m: [31], precipitation_probability: [] } });
  assert.match(result.rows[0], /2026-10-11T14:00/);
  assert.match(result.rows[0], /31 °C/);
  assert.match(result.rows[0], /—%/);
});
test('empty feed stays empty and large feeds are bounded', () => {
  assert.deepEqual(environmentVisual({ events: [] }).rows, []);
  assert.equal(environmentVisual({ events: Array.from({ length: 50 }, () => ({ title: 'x' })) }).rows.length, 8);
});
