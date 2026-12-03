import test from 'node:test';
import assert from 'node:assert/strict';
import { parseCameraPoseWatch, cameraPoseWatchMatched } from '../lib/camera-pose-watch.ts';

test('parses a specific pose and spoken reaction', () => {
  assert.deepEqual(parseCameraPoseWatch('นีว่า เมื่อไอซ์ยกมือ ให้พูดว่า เห็นแล้ว'), { pose: 'ยกมือ', reply: 'เห็นแล้ว' });
  assert.deepEqual(parseCameraPoseWatch('ถ้าฉันชูสองนิ้ว บอกว่า พร้อมถ่ายแล้ว'), { pose: 'ชูสองนิ้ว', reply: 'พร้อมถ่ายแล้ว' });
});

test('ordinary camera requests are not pose watches', () => {
  assert.equal(parseCameraPoseWatch('เปิดกล้องให้หน่อย'), null);
  assert.equal(parseCameraPoseWatch('ตอนนี้ไอซ์ทำอะไร'), null);
  assert.equal(cameraPoseWatchMatched('WATCH_MATCH: uncertain'), false);
  assert.equal(cameraPoseWatchMatched('WATCH_MATCH: yes'), true);
});
