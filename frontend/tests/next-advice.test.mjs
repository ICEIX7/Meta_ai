import test from 'node:test';
import assert from 'node:assert/strict';
import {SecretarySession,secretaryNextAdvice,secretaryContext} from '../lib/secretary.ts';

test('next-step advice is scoped, read-only and never restarts uncertain effects',()=>{
 const session=new SecretarySession();session.create('chat:a','งาน',['เปิดเว็บ','ส่งข้อความ']);
 assert.match(secretaryNextAdvice(session.plan,'chat:a'),/ข้อ 1/);
 assert.equal(session.plan.steps[0].status,'pending');
 assert.match(secretaryNextAdvice(session.plan,'chat:b'),/ยังไม่มีแผน/);
 assert.equal(secretaryContext(session.plan,'chat:b'),undefined);
 session.plan.steps[0].status='needs_attention';
 assert.match(secretaryNextAdvice(session.plan,'chat:a'),/อาจทำไปบางส่วน/);
 assert.match(secretaryNextAdvice(session.plan,'chat:a'),/ไม่เริ่มซ้ำ/);
 assert.equal(secretaryContext(session.plan,'chat:a').steps.length,2);
});

test('completed and cancelled plans are not silently resumed',()=>{
 const session=new SecretarySession();session.create('a','งาน',['เปิดเว็บ']);
 session.plan.steps[0].status='completed';
 assert.match(secretaryNextAdvice(session.plan,'a'),/ตรวจว่าได้ผลตามเป้าหมาย/);
 session.pause(true);
 assert.match(secretaryNextAdvice(session.plan,'a'),/ยกเลิกแล้ว/);
});
