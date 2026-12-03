import test from 'node:test';
import assert from 'node:assert/strict';
import {parseInventoryQuestion,inventoryAnswer} from '../lib/inventory-question.ts';

test('screenshot questions read inventory rather than opening apps',()=>{
 assert.deepEqual(parseInventoryQuestion('ตอนนี้ไอซ์เปิดโปรแกรมอะไรบ้าง'),{kind:'apps'});
 assert.deepEqual(parseInventoryQuestion('นีว่าตอนนี้ไอซ์เปิดแท็บอะไรบ้างในกูเกิ้ลโคม'),{kind:'tabs',browser:'Google Chrome'});
 assert.deepEqual(parseInventoryQuestion('show all open tabs in Chrome'),{kind:'tabs',browser:'Google Chrome'});
 assert.deepEqual(parseInventoryQuestion('ดูโปรแกรมทั้งหมดที่เปิดอยู่'),{kind:'apps'});
 for(const text of ['นีว่าตอนนี้เปิดโปรแกรมอะไรไว้บ้าง?', 'ตอนนี้เปิดแอปอะไรเอาไว้บ้าง', 'ตอนนี้เปิดโปรแกรมไหนไว้ บ้าง'])assert.deepEqual(parseInventoryQuestion(text),{kind:'apps'},text);
 assert.deepEqual(parseInventoryQuestion('นีว่าเปิดแท็บไหนค้างไว้บ้างใน Chrome'),{kind:'tabs',browser:'Google Chrome'});
 for(const text of ['เปิด Chrome','เปิดโปรแกรม Calculator','เปิดแท็บใหม่','ปิดทุกแอป','เปิดทุกแอป','ไม่ต้องดูรายชื่อแอป','what is Chrome'])assert.equal(parseInventoryQuestion(text),null,text);
});

const now=Date.now(),snapshot={available:true,observedAt:new Date(now).toISOString(),applicationsComplete:true,tabsComplete:['Google Chrome'],applications:[{appName:'Google Chrome'},{appName:'Code'},{appName:'LINE'}],tabs:[{browser:'Google Chrome',title:'Adam Levine - Lost Stars',url:'https://youtube.com',domain:'youtube.com'},{browser:'Google Chrome',title:'Smart Farm - GitHub',url:'https://github.com',domain:'github.com'},{browser:'Microsoft Edge',title:'Other browser tab',url:'https://example.com',domain:'example.com'}]};
test('reports all observed apps, not just the foreground one',()=>{
 const answer=inventoryAnswer({kind:'apps'},snapshot,now);
 for(const name of ['Google Chrome','Code','LINE'])assert.ok(answer.includes(name));
 assert.match(answer,/3 แอป/);
});
test('browser query includes actual tab names only from requested browser',()=>{
 const answer=inventoryAnswer({kind:'tabs',browser:'Google Chrome'},snapshot,now);
 assert.match(answer,/Lost Stars/);assert.match(answer,/Smart Farm/);assert.match(answer,/2 แท็บ/);
 assert.doesNotMatch(answer,/Other browser tab/);
});
test('missing, stale or denied inventory is not guessed from earlier observations',()=>{
 for(const value of [undefined,{...snapshot,available:false},{...snapshot,observedAt:new Date(now-31000).toISOString()}]){
  const answer=inventoryAnswer({kind:'apps'},value,now);assert.match(answer,/ยังอ่านรายการปัจจุบัน/);assert.doesNotMatch(answer,/Google Chrome/);
 }
 assert.match(inventoryAnswer({kind:'tabs',browser:'Safari'},snapshot,now),/ยังอ่านรายการแท็บไม่ครบ/);
});
