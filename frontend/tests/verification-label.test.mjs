import test from 'node:test';
import assert from 'node:assert/strict';
import { verificationLabel } from '../lib/verification-label.ts';

test('passing system checks does not claim semantic correctness', () => {
  const label = verificationLabel({ passed: true });
  assert.match(label.detail, /ไม่ใช่การรับรอง/);
  assert.doesNotMatch(label.title + label.detail, /All checks passed|Result verified/);
});

test('clarification and failures are not successful verification', () => {
  assert.match(verificationLabel({ passed: false, status: 'needs_clarification' }).detail, /ยังไม่ได้ลงมือทำ/);
  assert.match(verificationLabel({ passed: false }).detail, /ยังไม่ยืนยัน/);
});
