import test from 'node:test';
import assert from 'node:assert/strict';
import {InterruptedTurnMemory,isConversationalCorrection} from '../lib/interrupted-turn.ts';
import {canInterruptReply} from '../lib/conversation-runtime.ts';

test('interruption carries recent user, interrupted reply and only completed chunks',()=>{
 const memory=new InterruptedTurnMemory();memory.begin('chat','หนึ่ง สอง สาม','อธิบายสามข้อ');memory.progress('chat','หนึ่ง ');
 memory.interrupt('chat','ไม่ใช่ ขอเฉพาะข้อสอง',1000);
 const turn=memory.take('chat','ไม่ใช่ ขอเฉพาะข้อสอง',1100);
 assert.equal(turn.previousUser,'อธิบายสามข้อ');assert.equal(turn.reply,'หนึ่ง สอง สาม');assert.equal(turn.heardPrefix,'หนึ่ง ');
 assert.equal(turn.delivery,'interrupted_not_fully_heard');assert.equal(memory.take('chat','ไม่ใช่ ขอเฉพาะข้อสอง',1100),undefined);
});
test('completed speech, stale interruptions and different chats or commands are never reused',()=>{
 for(const [scope,text,time] of [['other','แก้',1100],['chat','คำสั่งอื่น',1100],['chat','แก้',181001]]){
  const memory=new InterruptedTurnMemory();memory.begin('chat','เก่า','คำถาม');memory.interrupt('chat','แก้',1000);assert.equal(memory.take(scope,text,time),undefined);
 }
 const memory=new InterruptedTurnMemory();memory.begin('chat','ตอบจบแล้ว','ถาม');memory.complete('chat');memory.interrupt('chat','แก้');assert.equal(memory.take('chat','แก้'),undefined);
});
test('unaddressed corrections require an engaged conversation, verified isolated non-echo speech',()=>{
 const safe={accepted:true,verifiedSpeech:true,overlapping:false,echo:false,addressed:false,stopRequested:false,sameScope:true,samePlayback:true,engaged:true,correction:true};
 assert.equal(isConversationalCorrection('ไม่ใช่ หมายถึงวันพรุ่งนี้'),true);assert.equal(canInterruptReply(safe),true);
 for(const patch of [{engaged:false},{correction:false},{echo:true},{overlapping:true},{samePlayback:false},{verifiedSpeech:false}])assert.equal(canInterruptReply({...safe,...patch}),false);
});
