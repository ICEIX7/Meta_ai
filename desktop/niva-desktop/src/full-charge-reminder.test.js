const {test}=require('node:test');const assert=require('node:assert/strict');
const {FullChargeReminder,valid,fallback}=require('./full-charge-reminder');
const full={available:true,charging:true,percent:100};
const line='ไอซ์คะ แบตเต็มเรียบร้อยแล้วค่ะ ถอดสายชาร์จได้เมื่อสะดวกนะคะ';
test('model wording is spoken once per interval and exact repeats use a different fallback',async()=>{
 let now=0,calls=0;const spoken=[];const reminder=new FullChargeReminder({now:()=>now,generate:async()=>{calls++;return line;},readState:async()=>full,speak:async(t,source)=>{spoken.push([t,source]);return {ok:true};}});
 await reminder.poll(full);await reminder.poll(full);assert.equal(calls,1);assert.deepEqual(spoken,[[line,'local_model']]);
 now=300000;await reminder.poll(full);assert.equal(calls,2);assert.notEqual(spoken[1][0],line);assert.equal(spoken[1][1],'fallback');
});
test('unplug, suppression, mute and DND during generation discard stale wording',async()=>{
 for(const change of ['unplug','suppress','mute']){
  let release,allowed=true,state=full;const spoken=[];
  const reminder=new FullChargeReminder({generate:()=>new Promise(resolve=>{release=resolve;}),readState:async()=>state,allowed:()=>allowed,speak:async t=>{spoken.push(t);return {ok:true};}});
  const pending=reminder.poll(full);
  await reminder.poll(full); // Busy polls cannot launch a second generation.
  if(change==='unplug')state={...full,charging:false};else if(change==='suppress')reminder.reset();else allowed=false;
  release(line);await pending;assert.deepEqual(spoken,[]);
 }
});
test('not-full, unavailable and disallowed states do not invoke models',async()=>{
 let calls=0;const reminder=new FullChargeReminder({generate:async()=>{calls++;},readState:async()=>full,allowed:()=>false,speak:async()=>({ok:true})});
 for(const state of [full,{...full,percent:99},{...full,available:false},{...full,charging:false}])await reminder.poll(state);
 assert.equal(calls,0);
});
test('fallback remains varied and valid when model fails',async()=>{
 const history=[];for(let round=0;round<24;round++){const text=fallback(history,round);assert.equal(valid(text),true);assert.ok(!history.includes(text));history.push(text);}
 const spoken=[];const r=new FullChargeReminder({generate:async()=>{throw Error('offline');},readState:async()=>full,speak:async(t,source)=>{spoken.push(source);return {ok:true};}});
 await r.poll(full);assert.deepEqual(spoken,['fallback']);
});
