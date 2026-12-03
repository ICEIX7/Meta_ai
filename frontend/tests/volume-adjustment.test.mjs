import test from 'node:test';
import assert from 'node:assert/strict';
import {parseVolumeAdjustment, isExplicitVolumeAdjustmentRequest, mergeVolumeAdjustment, VOLUME_FOLLOWUP_WINDOW_MS} from '../lib/volume-adjustment.ts';

test('questions, hypotheticals and prohibitions never change volume locally', () => {
  for (const command of ['ไม่ต้องลดเสียงทั้งเครื่อง 10%', 'อย่าเพิ่มเสียง', 'ลดเสียงทั้งเครื่องยังไง', 'ทำไมเสียงเบา', 'ถ้าลดเสียงสิบเปอร์เซ็นต์จะเป็นยังไง', "don't lower the volume by ten percent"]) {
    assert.equal(isExplicitVolumeAdjustmentRequest(command), false, command);
    assert.equal(parseVolumeAdjustment(command, true), null, command);
  }
  assert.equal(isExplicitVolumeAdjustmentRequest('ช่วยลดเสียงทั้งเครื่อง 10% ได้ไหม'), true);
  assert.equal(parseVolumeAdjustment('ช่วยลดเสียงทั้งเครื่อง 10% ได้ไหม').percent, 10);
});

test('screenshot conversation retains system scope across a wake-only delay', () => {
  let pending = mergeVolumeAdjustment(parseVolumeAdjustment('ลดเสียงทั้งเครื่อง'), null, 1000);
  assert.equal(pending.scope, 'system');
  assert.equal(pending.percent, undefined);
  // Wake acknowledgements do not reset the pending volume turn.
  pending = mergeVolumeAdjustment(parseVolumeAdjustment('ลดเสียงสิบเปอร์เซ็นต์'), pending, 121000);
  assert.deepEqual(pending, {direction:'down', scope:'system', percent:10, createdAt:121000});
});

test('scope and amount merge in either order without changing direction', () => {
  const pending = mergeVolumeAdjustment(parseVolumeAdjustment('เพิ่มเสียงยี่สิบเปอร์เซ็นต์'), null, 1000);
  const next = mergeVolumeAdjustment(parseVolumeAdjustment('ทั้งเครื่อง', true), pending, 61000);
  assert.equal(next.direction, 'up');
  assert.equal(next.scope, 'system');
  assert.equal(next.percent, 20);
  const scoped = mergeVolumeAdjustment(parseVolumeAdjustment('ลดเสียง YouTube'), null, 1000);
  assert.equal(mergeVolumeAdjustment(parseVolumeAdjustment('ten percent', true), scoped, 61000).scope, 'youtube');
});

test('Thai, English, digits and repeated wake words parse the same percentage', () => {
  for(const command of ['ลดเสียงสิบเปอร์เซ็นต์','ลดเสียง๑๐%','lower the volume by ten percent','volume down 10%', 'ลดเสียงสิบเปอร์เซ็นต์ให้หน่อยค่ะ', 'lower the volume by ten percent please', 'นีว่า, นี่ว่า, NIVA, ไอ้นีว่า ลดเสียง 10%']) {
    assert.equal(parseVolumeAdjustment(command)?.percent, 10, command);
  }
  for(const command of ['ลดเสียง130%','ลดเสียง-10%','ลดเสียง 10 นาที','เปิดเพลง 30','หาเพลงสิบเปอร์เซ็นต์']) {
    assert.equal(parseVolumeAdjustment(command, true), null, command);
  }
});

test('expired scope is not reused and zero is never clamped to one', () => {
  const pending = {direction:'up', scope:'system', createdAt:1000};
  assert.equal(mergeVolumeAdjustment({percent:10}, pending, 1001+VOLUME_FOLLOWUP_WINDOW_MS).scope, undefined);
  assert.equal(parseVolumeAdjustment('ลดเสียง 0%').percent, 0);
});
