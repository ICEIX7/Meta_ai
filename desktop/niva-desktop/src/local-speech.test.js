const test=require('node:test');
const assert=require('node:assert/strict');
const {EventEmitter}=require('node:events');
const {createLocalSpeech}=require('./local-speech');

function fixture(){
 const jobs=[];
 const speech=createLocalSpeech({platform:'darwin',start:(file,args,options)=>{
  const child=new EventEmitter();child.kill=()=>{child.killed=true;};
  jobs.push({file,args,options,child});return child;
 }});
 return {speech,jobs};
}
test('local Thai speech waits for process completion and never uses a shell',async()=>{
 const {speech,jobs}=fixture();let done=false;
 const pending=speech.speak('ว่าไงคะ').then(value=>{done=true;return value;});
 assert.equal(done,false);assert.equal(jobs[0].file,'/usr/bin/say');
 assert.deepEqual(jobs[0].args,['-v','Kanya','-r','165','--','ว่าไงคะ']);
 assert.equal(jobs[0].options.shell,false);
 jobs[0].child.emit('close',0);assert.deepEqual(await pending,{ok:true});
});
test('stop releases pending speech and late exits cannot complete newer speech',async()=>{
 const {speech,jobs}=fixture();const first=speech.speak('หนึ่ง');
 speech.stop();assert.equal(jobs[0].child.killed,true);assert.equal((await first).cancelled,true);
 const second=speech.speak('สอง');jobs[0].child.emit('close',0);
 jobs[1].child.emit('close',0);assert.equal((await second).ok,true);
});
test('invalid text never starts a process and failures resolve explicitly',async()=>{
 const {speech,jobs}=fixture();assert.equal((await speech.speak('')).ok,false);assert.equal(jobs.length,0);
 const pending=speech.speak('hello');jobs[0].child.emit('error',new Error('missing voice'));
 assert.equal((await pending).ok,false);
});
