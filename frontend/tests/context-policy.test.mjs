import test from 'node:test';
import assert from 'node:assert/strict';
import { isContentInterpretation, isProjectRequest, referencesCurrentContext, matchKnownProject, shouldUseEditorContext, observedBrowser, pageMatchesObservation, requestsContextInventory } from '../lib/context-policy.ts';

test('work review requests use project discovery without requiring the word code', () => {
  for (const text of ['ดูงานให้หน่อย', 'ตรวจงาน ai os ให้หน่อย']) assert.equal(referencesCurrentContext(text), true);
  assert.equal(referencesCurrentContext('อยากกินหมูกรอบ'), false);
});

test('content interpretation is not a playback command or the word strange', () => {
  for (const text of ['ช่วยดูแปลเนื้อหาของเพลง Lost Stars ให้หน่อย', 'สรุปความหมายเพลงนี้', 'translate this song', 'เพลง Cool for the Summer เนื้อหาสื่อถึงอะไร']) assert.equal(isContentInterpretation(text), true);
  for (const text of ['เปิดเพลง Lost Stars', 'หาเพลงแปลกๆ', 'เล่นเพลงขึ้นใจ']) assert.equal(isContentInterpretation(text), false);
});

test('browser inspection requires fresh observed browser and matching page', () => {
  const now = Date.parse('2026-10-11T06:00:00Z');
  const context = {available:true, appName:'Microsoft Edge', observedAt:new Date(now-5000).toISOString(), activeBrowserTab:{domain:'www.netflix.com'}};
  assert.equal(observedBrowser(context, now), 'Microsoft Edge');
  for (const patch of [{appName:'Code'}, {redacted:true}, {observedAt:'invalid'}, {observedAt:new Date(now-60001).toISOString()}, {observedAt:new Date(now+1000).toISOString()}]) {
    assert.equal(observedBrowser({...context,...patch},now), undefined);
  }
  assert.equal(pageMatchesObservation({ok:true,url:'https://www.netflix.com/watch/123'}, 'www.netflix.com'), true);
  assert.equal(pageMatchesObservation({ok:true,url:'https://github.com'}, 'www.netflix.com'), false);
  assert.equal(pageMatchesObservation({ok:false,url:'https://www.netflix.com'}, 'www.netflix.com'), false);
  assert.equal(pageMatchesObservation({ok:true,url:'https://www.netflix.com/watch/123'}, 'www.netflix.com', 'https://www.netflix.com/watch/456'), false);
  assert.equal(pageMatchesObservation({ok:true,url:'https://example.com/doc?a=2'}, 'example.com', 'https://example.com/doc?a=1'), false);
  assert.equal(pageMatchesObservation({ok:true,url:'https://example.com/doc#section'}, 'example.com', 'https://example.com/doc'), true);
  assert.equal(pageMatchesObservation({ok:true,url:'https://example.com/doc?a=2'}, 'example.com', 'https://example.com', true), true);
  assert.equal(pageMatchesObservation({ok:true,url:'https://other.com/doc'}, 'example.com', 'https://example.com', true), false);
});

test('ordinary tasks do not collect the background app and tab inventory', () => {
  for (const text of ['ตอนนี้ดูหนังอะไร', 'แก้โค้ดนี้', 'เปิดเพลง']) assert.equal(requestsContextInventory(text), false);
  for (const text of ['ดูทุกแท็บ', 'โปรแกรมที่เปิดอยู่มีอะไร', 'list all windows', 'ดูโปรแกรมที่เปิดในเครื่อง', 'ช่วยดูโปรแกรมที่เปิดในเครื่องหน่อย', 'ตอนนี้ผมเปิดโปรแกรมอะไรบ้าง']) assert.equal(requestsContextInventory(text), true);
});

test('implicit requests use the foreground editor, never a background editor over a browser', () => {
  for (const text of ['อันนี้คืออะไร', 'ช่วยตรวจหน่อย', 'ทำต่อให้หน่อย', 'explain this']) {
    assert.equal(shouldUseEditorContext(text, 'Visual Studio Code', false), true);
    assert.equal(shouldUseEditorContext(text, 'Google Chrome', true), false);
  }
  assert.equal(shouldUseEditorContext('ดู code ให้หน่อย', 'Google Chrome', true), false);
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
