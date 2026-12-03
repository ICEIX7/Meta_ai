import test from 'node:test';
import assert from 'node:assert/strict';
import { canProvideCoughCare, coughCareMessage } from '../lib/cough-policy.ts';

test('noise and ASR guesses cannot confirm a cough', () => {
  for (const value of [false, undefined, null, 'cough', 3]) {
    assert.equal(canProvideCoughCare(value), false);
  }
  assert.equal(canProvideCoughCare(true), true);
});

test('care distinguishes confirmed symptoms from unknown symptoms and includes a source', () => {
  assert.match(coughCareMessage, /ยังไม่ทราบ/);
  assert.match(coughCareMessage, /ไม่ใช่การวินิจฉัย/);
  assert.match(coughCareMessage, /https:\/\/www.nhs.uk\/symptoms\/cough\//);
  assert.match(coughCareMessage, /ยังไม่ได้ส่งข้อมูล/);
  assert.doesNotMatch(coughCareMessage, /ยืนยันได้ว่าได้ยิน/);
});
