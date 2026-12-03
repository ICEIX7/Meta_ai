import test from 'node:test';
import assert from 'node:assert/strict';
import {consumeExecutionStream} from '../lib/execution-stream.ts';
const record=(event,run_id='test')=>JSON.stringify({event,run_id})+'\n';

test('split records and a final record without newline work; request is sent once',async()=>{
 const original=globalThis.fetch;let calls=0;const received=[];
 globalThis.fetch=async()=>{calls++;return new Response(new ReadableStream({start(c){const data=record('started')+record('completed').trim();c.enqueue(new TextEncoder().encode(data.slice(0,9)));c.enqueue(new TextEncoder().encode(data.slice(9)));c.close();}}),{headers:{'X-NIVA-Run-Id':'test'}});};
 try{assert.equal(await consumeExecutionStream('http://local',{method:'POST'},e=>received.push(e.event)),'test');assert.deepEqual(received,['started','completed']);assert.equal(calls,1);}finally{globalThis.fetch=original;}
});

test('truncated and cross-run streams fail without retry; known run is abandoned',async()=>{
 const original=globalThis.fetch;
 try{for(const body of [record('started'),record('completed','other')]){
  let calls=0;const abandoned=[];
  globalThis.fetch=async()=>{calls++;return new Response(body,{headers:{'X-NIVA-Run-Id':'test'}});};
  await assert.rejects(consumeExecutionStream('http://local',{method:'POST'},()=>{},{abandon:id=>abandoned.push(id)}));
  assert.equal(calls,1);assert.deepEqual(abandoned,['test']);
 }}finally{globalThis.fetch=original;}
});

test('inactivity aborts the stream and cancels only its own run once',async()=>{
 const original=globalThis.fetch;let calls=0;
 globalThis.fetch=async(_,init)=>{calls++;return new Response(new ReadableStream({start(c){c.enqueue(new TextEncoder().encode(record('started')));init.signal.addEventListener('abort',()=>c.error(init.signal.reason),{once:true});}}),{headers:{'X-NIVA-Run-Id':'test'}});};
 try{
  const abandoned=[];
  await assert.rejects(consumeExecutionStream('http://local',{method:'POST'},()=>{},{idleMs:15,totalMs:1000,abandon:id=>abandoned.push(id)}),/ไม่ส่งคำสั่งซ้ำ/);
  assert.equal(calls,1);assert.deepEqual(abandoned,['test']);
 }finally{globalThis.fetch=original;}
});

test('user cancellation aborts its stream without submitting a replacement request',async()=>{
 const original=globalThis.fetch;let calls=0;
 const controller=new AbortController();
 globalThis.fetch=async(_,init)=>{calls++;return new Response(new ReadableStream({start(c){c.enqueue(new TextEncoder().encode(record('started')));init.signal.addEventListener('abort',()=>c.error(init.signal.reason),{once:true});}}));};
 try{
  const abandoned=[];
  const pending=consumeExecutionStream('http://local',{method:'POST',signal:controller.signal},()=>controller.abort(new Error('user cancelled')),{abandon:id=>abandoned.push(id)});
  await assert.rejects(pending,/user cancelled/);
  assert.equal(calls,1);assert.deepEqual(abandoned,['test']);
 }finally{globalThis.fetch=original;}
});

test('completed response succeeds even when HTTP never closes',async()=>{
 const original=globalThis.fetch;let cancelled=0;
 globalThis.fetch=async()=>new Response(new ReadableStream({start(c){c.enqueue(new TextEncoder().encode(record('completed')+record('closed')));},cancel(){cancelled++;}}),{headers:{'X-NIVA-Run-Id':'test'}});
 try{
  const events=[],abandoned=[];
  assert.equal(await consumeExecutionStream('http://local',{method:'POST'},event=>events.push(event.event),{idleMs:15,totalMs:100,abandon:id=>abandoned.push(id)}),'test');
  assert.deepEqual(events,['completed']);assert.deepEqual(abandoned,[]);assert.equal(cancelled,1);
 }finally{globalThis.fetch=original;}
});
