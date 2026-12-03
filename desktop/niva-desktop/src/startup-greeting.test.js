const test=require('node:test');
const assert=require('node:assert/strict');
const fs=require('node:fs');
const os=require('node:os');
const path=require('node:path');
const {GREETING,bootIdentifier,claimStartupGreeting,settleStartupGreeting}=require('./startup-greeting');

test('boot identity comes from stable boot time, not renderer launch time',()=>{
 assert.equal(bootIdentifier('{ sec = 1792680000, usec = 123 } Thu Oct 22'), '1792680000');
 for(const value of ['',null,'unknown','{ usec = 123 }','{ sec = 0 }'])assert.equal(bootIdentifier(value),null);
});

test('greeting is claimed once per boot across app and renderer restarts',()=>{
 const directory=fs.mkdtempSync(path.join(os.tmpdir(),'niva-startup-test-'));
 try{
  const first=claimStartupGreeting(directory,'1001',true);
  assert.equal(first.text,GREETING);
  assert.equal(claimStartupGreeting(directory,'1001',true).reason,'pending');
  assert.equal(settleStartupGreeting(directory,'1001',first.lease,true).ok,true);
  assert.equal(claimStartupGreeting(directory,'1001',true).reason,'already-claimed');
  assert.equal(claimStartupGreeting(directory,'1001',true).ok,false);
  assert.equal(claimStartupGreeting(directory,'1002',true).ok,true);
 }finally{fs.rmSync(directory,{recursive:true,force:true});}
});

test('not-started failure releases its lease; started speech never replays',()=>{
 const directory=fs.mkdtempSync(path.join(os.tmpdir(),'niva-startup-test-'));
 try{
  const first=claimStartupGreeting(directory,'1001',true);
  assert.equal(settleStartupGreeting(directory,'1001','wrong',false).ok,false);
  assert.equal(settleStartupGreeting(directory,'1001',first.lease,false).retry,true);
  const second=claimStartupGreeting(directory,'1001',true);
  assert.equal(second.ok,true);assert.notEqual(second.lease,first.lease);
  assert.equal(settleStartupGreeting(directory,'1001',second.lease,true).ok,true);
  assert.equal(settleStartupGreeting(directory,'1001',second.lease,false).retry,false);
  assert.equal(claimStartupGreeting(directory,'1001',true).ok,false);
 }finally{fs.rmSync(directory,{recursive:true,force:true});}
});

test('renderer crash before audio starts expires the reservation, not the whole boot',()=>{
 const directory=fs.mkdtempSync(path.join(os.tmpdir(),'niva-startup-test-'));
 try{
  const old=claimStartupGreeting(directory,'1001',true,1000);
  assert.equal(claimStartupGreeting(directory,'1001',true,2000).reason,'pending');
  const next=claimStartupGreeting(directory,'1001',true,32000);
  assert.equal(next.ok,true);
  assert.equal(settleStartupGreeting(directory,'1001',old.lease,true).ok,false);
  assert.equal(settleStartupGreeting(directory,'1001',next.lease,true).ok,true);
 }finally{fs.rmSync(directory,{recursive:true,force:true});}
});

test('quiet or busy startup is consumed without a delayed surprise greeting',()=>{
 const directory=fs.mkdtempSync(path.join(os.tmpdir(),'niva-startup-test-'));
 try{
  assert.equal(claimStartupGreeting(directory,'1001',false).reason,'quiet-or-busy');
  assert.equal(claimStartupGreeting(directory,'1001',true).reason,'already-claimed');
 }finally{fs.rmSync(directory,{recursive:true,force:true});}
});

test('missing boot identity and receipt failures never cause repeated greetings',()=>{
 const directory=fs.mkdtempSync(path.join(os.tmpdir(),'niva-startup-test-'));
 try{
  assert.equal(claimStartupGreeting(directory,null,true).ok,false);
  assert.equal(fs.readdirSync(directory).length,0);
  const file=path.join(directory,'not-a-directory');fs.writeFileSync(file,'x');
  assert.equal(claimStartupGreeting(file,'1001',true).reason,'receipt-unavailable');
 }finally{fs.rmSync(directory,{recursive:true,force:true});}
});
