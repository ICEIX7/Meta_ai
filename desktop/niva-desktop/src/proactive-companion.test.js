const test=require('node:test');
const assert=require('node:assert/strict');
const {ProactiveCompanion}=require('./proactive-companion');

test('proactive speech is bounded and rotates conversational impulses',async()=>{
  let at=new Date('2026-10-31T10:00:00+07:00');
  const generated=[],spoken=[];
  const companion=new ProactiveCompanion({idleSeconds:()=>30,allowed:()=>true,now:()=>at,
    generate:async payload=>{generated.push(payload);return `ชวนคุย ${payload.impulse}`;},
    speak:async text=>{spoken.push(text);return {ok:true};}});
  await companion.poll();
  for(let index=0;index<10;index++){at=new Date(at.getTime()+26*60_000);await companion.poll();}
  assert.equal(spoken.length,8);
  assert.ok(new Set(generated.map(item=>item.impulse)).size>1);
});

test('proactive speech avoids short away periods and resumes for active use',async()=>{
  let at=new Date('2026-10-31T10:00:00+07:00'),idle=300,spoken=0;
  const companion=new ProactiveCompanion({idleSeconds:()=>idle,allowed:()=>true,now:()=>at,
    generate:async()=>null,speak:async()=>{spoken++;return {ok:true};}});
  await companion.poll();
  assert.equal(spoken,0);
  idle=30;at=new Date(at.getTime()+26*60_000);await companion.poll();
  assert.equal(spoken,1);
});

test('proactive speech stays quiet outside daytime',async()=>{
  let called=false;
  const companion=new ProactiveCompanion({idleSeconds:()=>0,allowed:()=>true,
    now:()=>new Date('2026-10-31T23:00:00+07:00'),generate:async()=>null,
    speak:async()=>{called=true;return {ok:true};}});
  await companion.poll();assert.equal(called,false);
});

test('reflection receives bounded secretary context',async()=>{
  let payload=null;
  const companion=new ProactiveCompanion({idleSeconds:()=>0,allowed:()=>true,
    now:()=>new Date('2026-10-31T10:00:00+07:00'),context:async()=>({today:{pendingReminderCount:2}}),
    generate:async value=>{payload=value;return null;},speak:async()=>({ok:false})});
  await companion.poll();
  assert.equal(payload.context.today.pendingReminderCount,2);
});
