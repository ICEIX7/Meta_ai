const test = require('node:test');
const assert = require('node:assert/strict');
const { dueReminders, reminderAnnouncement,createStoredReminder,acknowledgeReminder,deliverDueReminders } = require('./reminder-policy');

test('persisted pending reminders survive reload and completed reminders are not replayed', () => {
  const items = JSON.parse(JSON.stringify([
    { id: 'a', status: 'pending', dueAt: 1000, message: 'Work' },
    { id: 'b', status: 'completed', dueAt: 1000, message: 'Done' },
    { id: 'c', status: 'pending', dueAt: 5000, message: 'Later' },
    { id: 'd', status: 'pending', dueAt: 'invalid', message: 'Bad' },
  ]));
  assert.deepEqual(dueReminders(items, 2000).map(item => item.id), ['a']);
  items[0].status = 'completed';
  assert.deepEqual(dueReminders(items, 2000), []);
});

test('late reminder reports actual elapsed minutes instead of pretending scheduled time is now', () => {
  const dueAt = Date.parse('2026-10-16T03:00:00Z');
  assert.match(reminderAnnouncement({ dueAt, message: 'พัก' }, dueAt + 17 * 60000), /17 นาที/);
  assert.match(reminderAnnouncement({ dueAt, message: 'พัก' }, dueAt), /10:00/);
});

test('saved reminder readback is required before claiming successful creation',()=>{
 let items=[];const read=()=>structuredClone(items),write=value=>{items=structuredClone(value);};
 const result=createStoredReminder({message:'ประชุม Project 123',dueAt:2000},{read,write,now:()=>1000,makeId:()=> 'r1'});
 assert.equal(result.verified,true);assert.equal(items[0].message,'ประชุม Project 123');
 assert.throws(()=>createStoredReminder({message:'work',dueAt:2000},{read:()=>[],write:()=>{},now:()=>1000}));
 assert.throws(()=>createStoredReminder({message:'work',dueAt:900},{read,write,now:()=>1000}));
});

test('delivery includes the actual topic, persists before notifying, and waits for speech acknowledgment',async()=>{
 let items=[{id:'r1',message:'ประชุม Project 123',dueAt:1000,status:'pending'}];const notifications=[],spoken=[];
 const read=()=>structuredClone(items),write=value=>{items=structuredClone(value);};
 const options={read,write,now:2000,makeId:()=> 'd1',notify:item=>{assert.equal(items[0].status,'notified');notifications.push(item.announcement);},emit:()=>{},speak:async item=>{spoken.push(item.announcement);return {ok:true,delegated:true};}};
 deliverDueReminders(options);await new Promise(resolve=>setImmediate(resolve));
 assert.match(notifications[0],/ประชุม Project 123/);assert.deepEqual(spoken,notifications);
 assert.equal(items[0].status,'notified');assert.equal(items[0].speechStatus,'pending');
 deliverDueReminders(options);assert.equal(notifications.length,1);
 assert.equal(acknowledgeReminder(items,'r1','wrong',true),false);
 assert.equal(acknowledgeReminder(items,'r1','d1',true),true);assert.equal(items[0].status,'completed');
 assert.equal(acknowledgeReminder(items,'r1','d1',true),false);
});

test('mute keeps notification but never speaks; DND defers delivery',()=>{
 let items=[{id:'r1',message:'กินข้าว',dueAt:1000,status:'pending'}],notifications=0;
 const options={read:()=>structuredClone(items),write:v=>{items=v;},now:2000,notify:()=>{notifications++;},emit:()=>{},speak:()=>assert.fail('must not speak'),voiceAllowed:()=>false};
 deliverDueReminders({...options,allowed:()=>false});assert.equal(items[0].status,'pending');assert.equal(notifications,0);
 deliverDueReminders(options);assert.equal(items[0].speechStatus,'muted');assert.equal(notifications,1);
});

test('failed delivery claim cannot notify or speak, and generic alarms invent no topic',()=>{
 assert.doesNotMatch(reminderAnnouncement({dueAt:1000,message:'แจ้งเตือนตามเวลา'},2000),/เรื่อง|ฝนตก/);
 assert.throws(()=>deliverDueReminders({read:()=>[{id:'r',status:'pending',message:'พัก',dueAt:1000}],write:()=>{throw Error('disk full');},now:2000,notify:()=>assert.fail('must persist first'),emit:()=>{},speak:()=>assert.fail('must persist first')}));
});

test('speech failure is unconfirmed, never retried by the next poll or falsely completed',async()=>{
 let items=[{id:'r1',message:'พัก',dueAt:1000,status:'pending'}],calls=0;
 const options={read:()=>structuredClone(items),write:v=>{items=v;},now:2000,makeId:()=> 'd1',notify:()=>{},emit:()=>{},speak:async()=>{calls++;throw Error('speaker unavailable');}};
 deliverDueReminders(options);await new Promise(resolve=>setImmediate(resolve));
 assert.equal(items[0].status,'notified');assert.equal(items[0].speechStatus,'not_confirmed');
 assert.equal(acknowledgeReminder(items,'r1','d1',true),false);
 deliverDueReminders(options);assert.equal(calls,1);
});

test('cancelled delivery cannot be acknowledged as completed',()=>{
 const items=[{id:'r1',deliveryId:'d1',status:'cancelled',speechStatus:'pending'}];
 assert.equal(acknowledgeReminder(items,'r1','d1',true),false);assert.equal(items[0].status,'cancelled');
});
