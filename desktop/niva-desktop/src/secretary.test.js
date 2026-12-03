const {test}=require('node:test');
const assert=require('node:assert/strict');
const {VolumeUndo}=require('./volume-undo');
const {inspectTwoTabs}=require('./two-tabs');
test('volume undo verifies current state, scope, expiry and single consumption',async()=>{
 let volume=30;let writes=0;let now=0;const undo=new VolumeUndo(()=>now);
 const read=async()=>volume,write=async n=>{volume=n;writes++;};
 undo.record('chat:a',70,30);
 assert.equal((await undo.undo('chat:b',read,write)).ok,false);
 const results=await Promise.all([undo.undo('chat:a',read,write),undo.undo('chat:a',read,write)]);
 assert.equal(results.filter(r=>r.ok).length,1);assert.equal(writes,1);assert.equal(volume,70);
 undo.record('chat:a',70,30);assert.equal((await undo.undo('chat:a',read,write)).ok,false);
 undo.record('chat:a',70,30);now=600001;assert.equal((await undo.undo('chat:a',read,write)).ok,false);
});
test('two tabs require consent, valid source content and no sensitive pages',async()=>{
 assert.equal((await inspectTwoTabs(()=>{throw Error('must not read');},()=>false)).available,false);
 const tabs=[{title:'One',url:'https://example.com/a',text:'Content one'},{title:'Two',url:'https://example.com/b',text:'Content two'}];
 const run=async script=>{assert.match(script,/Window changed/);return tabs.map(JSON.stringify).join('\n');};
 const result=await inspectTwoTabs(run);assert.equal(result.available,true);assert.equal(result.tabs[1].title,'Two');
 tabs[0].title='Sign in';assert.equal((await inspectTwoTabs(run)).available,false);
 assert.equal((await inspectTwoTabs(async()=>'{')).available,false);
 let enabled=true;assert.equal((await inspectTwoTabs(async()=>{enabled=false;return '';},()=>enabled)).available,false);
});
