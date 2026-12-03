import test from 'node:test';
import assert from 'node:assert/strict';
import {SecretarySession, explicitSequence, splitSecretarySteps, routineDefinition, requestedPlanIndex, readRoutines, saveRoutine, readSecretaryPlan, saveSecretaryPlan, removeSecretaryPlan} from '../lib/secretary.ts';

test('explicit steps preserve quoted content and bound plan size',()=>{
 assert.deepEqual(splitSecretarySteps('เปิด "เพลงแล้วเพลง" แล้วสรุปหน้านี้'),['เปิด "เพลงแล้วเพลง"','สรุปหน้านี้']);
 assert.equal(explicitSequence('วันนี้เหนื่อยแล้วอยากนอน'),null);
 assert.equal(explicitSequence(Array(9).fill('เปิด Chrome').join(' แล้ว')),null);
 assert.equal(requestedPlanIndex('ทำข้อแรกต่อ'),0);
});
test('verified sequential steps execute once; completed steps cannot replay',async()=>{
 const session=new SecretarySession();const ran=[];
 session.create('a','plan',['one','two']);
 await session.run('a',async c=>{ran.push(c);return true;},()=>true);
 await session.run('a',async()=>{throw Error('replay');},()=>true);
 assert.deepEqual(ran,['one','two']);
 await assert.rejects(session.run('a',async()=>true,()=>true,0));
});
test('unverified results stop and cannot silently retry partially performed work',async()=>{
 for(const outcome of [false,undefined]){
 const session=new SecretarySession();const ran=[];session.create('a','plan',['one','two']);
 await session.run('a',async c=>{ran.push(c);return outcome;},()=>true);
 assert.deepEqual(ran,['one']);assert.equal(session.plan.paused,true);
 await assert.rejects(session.run('a',async()=>true,()=>true));
 }
});
test('chat change and cancellation prevent later steps',async()=>{
 const s=new SecretarySession();s.create('a','plan',['one','two']);let current=true;const ran=[];
 await s.run('a',async c=>{ran.push(c);current=false;return true;},()=>current);
 assert.deepEqual(ran,['one']);assert.equal(s.plan.steps[0].status,'needs_attention');
 s.pause(true);await assert.rejects(s.run('a',async()=>true,()=>true));
 await assert.rejects(s.run('b',async()=>true,()=>true));
});
test('cannot skip prerequisites; selected step only executes one',async()=>{
 const s=new SecretarySession();s.create('a','plan',['one','two']);
 await assert.rejects(s.run('a',async()=>true,()=>true,1));
 await s.run('a',async()=>true,()=>true,0);
 assert.equal(s.plan.steps[1].status,'pending');
});
test('saving routines never executes them; corrupted storage is ignored',()=>{
 let data='invalid';const storage={getItem:()=>data,setItem:(_,v)=>{data=v;}};
 assert.deepEqual(readRoutines(storage),[]);
 const routine=routineDefinition('บันทึกกิจวัตรเริ่มงาน: เปิด Chrome แล้วสรุปหน้านี้');
 saveRoutine(storage,routine);assert.deepEqual(readRoutines(storage),[routine]);
 saveRoutine(storage,{...routine,steps:['ตรวจงาน']});assert.equal(readRoutines(storage).length,1);
});

function planStorage(){const data=new Map();return {getItem:key=>data.get(key)||null,setItem:(key,value)=>data.set(key,value)};}
test('restart restores a paused chat-scoped plan; unknown effects cannot replay',async()=>{
 const storage=planStorage();const first=new SecretarySession(p=>p&&saveSecretaryPlan(storage,p));
 first.create('a','plan',['one','two']);first.plan.steps[0].status='running';saveSecretaryPlan(storage,first.plan);
 const restored=new SecretarySession();restored.restore(readSecretaryPlan(storage,'a'));
 assert.equal(restored.plan.paused,true);assert.equal(restored.plan.steps[0].status,'needs_attention');
 assert.equal(readSecretaryPlan(storage,'b'),null);
 await assert.rejects(restored.run('a',async()=>{throw Error('must not execute');},()=>true));
 removeSecretaryPlan(storage,'a');assert.equal(readSecretaryPlan(storage,'a'),null);
});
test('completed effects remain completed and pending work requires an explicit run',async()=>{
 const storage=planStorage();const first=new SecretarySession(p=>p&&saveSecretaryPlan(storage,p));
 first.create('a','plan',['one','two']);await first.run('a',async()=>true,()=>true,0);
 const restored=new SecretarySession();restored.restore(readSecretaryPlan(storage,'a'));
 const calls=[];assert.equal(restored.plan.paused,true);assert.deepEqual(calls,[]);
 await restored.run('a',async c=>{calls.push(c);return true;},()=>true);
 assert.deepEqual(calls,['two']);
});
test('cancelled plans stay cancelled across pauses and restarts',async()=>{
 const storage=planStorage();const s=new SecretarySession(p=>p&&saveSecretaryPlan(storage,p));
 s.create('a','plan',['one']);s.pause(true);s.pause();
 const restored=new SecretarySession();restored.restore(readSecretaryPlan(storage,'a'));
 await assert.rejects(restored.run('a',async()=>true,()=>true));
});
test('corrupt, oversized, cross-chat and invalid statuses never restore a plan',()=>{
 const storage=planStorage();
 for(const raw of ['bad','x'.repeat(500001),JSON.stringify([{chatId:'a',title:'plan',paused:false,cancelled:false,steps:[{command:'one',status:'approved'}]}])]){
  storage.setItem('niva:secretary-plans',raw);assert.equal(readSecretaryPlan(storage,'a'),null);
 }
});
test('switching or deleting a chat during work cannot save late results over another plan',async()=>{
 const storage=planStorage();const s=new SecretarySession(p=>p&&saveSecretaryPlan(storage,p));
 s.create('a','plan',['one','two']);let finish;const waiting=new Promise(resolve=>{finish=resolve;});
 const task=s.run('a',()=>waiting,()=>true);
 removeSecretaryPlan(storage,'a');s.restore(null);finish(true);await task;
 assert.equal(readSecretaryPlan(storage,'a'),null);assert.equal(s.plan,null);
});
test('plan storage is bounded to twenty chats',()=>{
 const storage=planStorage();
 for(let i=0;i<25;i++){const s=new SecretarySession();s.create(String(i),'plan',['one']);saveSecretaryPlan(storage,s.plan);}
 assert.equal(readSecretaryPlan(storage,'0'),null);assert.ok(readSecretaryPlan(storage,'24'));
});
