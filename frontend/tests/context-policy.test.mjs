import test from 'node:test';
import assert from 'node:assert/strict';
import { isProjectRequest, matchKnownProject, shouldUseEditorContext } from '../lib/context-policy.ts';

test('implicit requests use the foreground editor, never a background editor over a browser', () => {
  for (const text of ['อันนี้คืออะไร', 'ช่วยตรวจหน่อย', 'ทำต่อให้หน่อย', 'explain this']) {
    assert.equal(shouldUseEditorContext(text, 'Visual Studio Code', false), true);
    assert.equal(shouldUseEditorContext(text, 'Google Chrome', true), false);
  }
  assert.equal(shouldUseEditorContext('ดู code ให้หน่อย', 'Google Chrome', true), true);
  assert.equal(shouldUseEditorContext('เปิดเพลง', 'Code', false), false);
});

test('coding requests are contextual but ordinary conversation is not forced into work', () => {
  for (const text of ['แก้โค้ดนี้', 'ตรวจโปรเจกต์', 'debug this function']) assert.equal(isProjectRequest(text), true);
  for (const text of ['สวัสดี', 'เปิดเพลง', 'อากาศวันนี้']) assert.equal(isProjectRequest(text), false);
});
test('only an unambiguous registered editor project is inferred', () => {
  const projects = [{ name: 'my-project', path: '/known/project' }];
  assert.equal(matchKnownProject('Code', 'app.py — my-project — Visual Studio Code', projects), '/known/project');
  assert.equal(matchKnownProject('Google Chrome', 'my-project', projects), undefined);
  assert.equal(matchKnownProject('Code', 'app.py — unknown — Visual Studio Code', projects), undefined);
  assert.equal(matchKnownProject('Code', 'my-project', [...projects, ...projects]), undefined);
});
