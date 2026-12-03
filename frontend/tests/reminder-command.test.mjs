import test from 'node:test';
import assert from 'node:assert/strict';
import { parseReminderCommand, parseIncompleteReminderCommand, parseReminderFollowUpTime,isReminderStatusQuestion,createVerifiedReminder } from '../lib/reminder-command.ts';

const now = Date.parse('2026-10-19T20:00:00+07:00');
const at = value => Date.parse(value + '+07:00');

test('one spoken sentence supplies both reminder and time in either order', () => {
  for (const [text, message, dueAt] of [
    ['อีก 20 นาทีเตือนให้พัก', 'พัก', now + 1200000],
    ['อีก 2 วินาทีเตือนประชุม Project 123', 'ประชุม Project 123', now + 2000],
    ['ตั้งเวลา 30 วินาที', 'แจ้งเตือนตามเวลา', now + 30000],
    ['เตือนพักอีก 1 นาที 10 วินาที', 'พัก', now + 70000],
    ['remind me to stretch in 5 seconds', 'stretch', now + 5000],
    ['นีว่า ช่วยเตือนฉันให้ดื่มน้ำอีกยี่สิบนาที', 'ดื่มน้ำ', now + 1200000],
    ['Niva ตั้ง แจ้งเตือนส่งงาน พรุ่งนี้ 9 โมงให้หน่อย', 'ส่งงาน', at('2026-10-20T09:00:00')],
    ['พรุ่งนี้เก้าโมงเตือนส่งงาน', 'ส่งงาน', at('2026-10-20T09:00:00')],
    ['ตั้งเตือนกินข้าวสองทุ่มครึ่ง', 'กินข้าว', at('2026-10-19T20:30:00')],
    ['เตือนประชุมพรุ่งนี้บ่ายสองครึ่ง', 'ประชุม', at('2026-10-20T14:30:00')],
    ['ตั้งแจ้งเตือนส่งงานอีก 1 ชั่วโมง 30 นาที', 'ส่งงาน', now + 5400000],
    ['เตือนส่งงานอีก ๓๐ นาที', 'ส่งงาน', now + 1800000],
    ['remind me to go to work in twenty minutes', 'go to work', now + 1200000],
    ['remind me to send README.md tomorrow at 9 AM', 'send README.md', at('2026-10-20T09:00:00')],
    ['เตือนส่งงานมะรืนเก้าโมง', 'ส่งงาน', at('2026-10-21T09:00:00')],
    ['เตือนส่งงาน 3 ไฟล์ เวลา 21:15', 'ส่งงาน 3 ไฟล์', at('2026-10-19T21:15:00')],
    ['เตือนบันทึกเวลาทำงาน ตอน 21:15', 'บันทึกเวลาทำงาน', at('2026-10-19T21:15:00')],
    ['เตือนส่งงานพรุ่งนี้เก้าจุดสามศูนย์', 'ส่งงาน', at('2026-10-20T09:30:00')],
    ['เตือนส่งงานพรุ่งนี้เที่ยงครึ่ง', 'ส่งงาน', at('2026-10-20T12:30:00')],
  ]) assert.deepEqual(parseReminderCommand(text, now), { message, dueAt }, text);
});

test('missing information asks only for that field, not unrelated desktop context', () => {
  assert.deepEqual(parseIncompleteReminderCommand('Niva ตั้ง แจ้งเตือนให้หน่อย', now), { message: undefined, dueAt: undefined });
  assert.deepEqual(parseIncompleteReminderCommand('เตือนให้ส่งงาน', now), { message: 'ส่งงาน', dueAt: undefined });
  assert.deepEqual(parseIncompleteReminderCommand('อีก 20 นาทีเตือนฉัน', now), { message: undefined, dueAt: now + 1200000 });
  assert.equal(parseReminderCommand('เตือนส่งงาน', now), null);
  assert.equal(parseReminderFollowUpTime('พรุ่งนี้เก้าโมง', now), at('2026-10-20T09:00:00'));
});

test('invalid and past explicit times never silently become a successful reminder', () => {
  for (const text of ['เตือนส่งงานเวลา 25:90', 'เตือนส่งงานวันนี้ 08:00', 'เตือนส่งงานอีก 0 นาที', 'เตือนส่งงานพรุ่งนี้ 13 PM']) {
    assert.equal(parseReminderCommand(text, now), null, text);
  }
  assert.equal(parseReminderCommand('ไม่ต้องเตือนส่งงานอีก 10 นาที', now), null);
  assert.equal(parseReminderCommand('วันนี้อากาศดี', now), null);
  assert.equal(parseReminderCommand('เตือนส่งงานวันศุกร์เก้าโมง', now), null);
  assert.equal(parseReminderCommand('เตือนส่งงานทุกวันเก้าโมง', now), null);
  assert.equal(parseIncompleteReminderCommand('มีระบบแจ้งเตือนไหม', now), null);
});

test('spoken alarm variants preserve a supplied topic and allow a generic clock alarm',()=>{
 const morning=Date.parse('2026-10-22T09:55:00+07:00'),dueAt=Date.parse('2026-10-22T10:00:00+07:00');
 for(const text of ['นี่ว่าตั้งแจ้ง เกินตอนสิบนาฬิกาให้หน่อย','ตั้งนาฬิกาปลุก 10:00','ตั้งแจ้งเตือนตอนสิบนาฬิกา'])
  assert.deepEqual(parseReminderCommand(text,morning),{message:'แจ้งเตือนตามเวลา',dueAt},text);
 for(const [text,message] of [['นีว่าตั้งแจ้งเตือนกินข้าวตอนสิบนาฬิกาให้หน่อย','กินข้าว'],['ตั้งนาฬิกาปลุก 10:00 เรื่องประชุม Project 123','ประชุม Project 123']])
  assert.deepEqual(parseReminderCommand(text,morning),{message,dueAt},text);
});

test('status questions cannot become new reminders',()=>{
 for(const text of ['ตอนนี้ตั้งนาฬิกาหรือยัง','ตั้งแจ้งเตือนแล้วหรือยัง','ดูรายการแจ้งเตือน','มีแจ้งเตือนอะไรบ้าง']){
  assert.equal(isReminderStatusQuestion(text),true,text);assert.equal(parseIncompleteReminderCommand(text),null,text);
 }
});

test('creation requires exact persisted readback, not just an affirmative response',async()=>{
 const request={message:'กินข้าว',dueAt:Date.now()+60000};let creates=0;
 const item={...request,id:'r1',status:'pending'};
 const bridge={createReminder:async()=>{creates++;return item;},listReminders:async()=>[item]};
 assert.equal((await createVerifiedReminder(bridge,request)).id,'r1');
 await assert.rejects(createVerifiedReminder({...bridge,listReminders:async()=>[]},request));
 await assert.rejects(createVerifiedReminder({...bridge,listReminders:async()=>[{...item,message:'ฝนตก'}]},request));
 await assert.rejects(createVerifiedReminder(undefined,request));assert.equal(creates,3);
});
