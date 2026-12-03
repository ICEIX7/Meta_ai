const test=require('node:test'),assert=require('node:assert/strict'),{EventEmitter}=require('node:events');
const {createSpeechRenderer}=require('./speech-renderer');
const tick=()=>new Promise(resolve=>setImmediate(resolve));
function fixture(){const jobs=[],removed=[];const renderer=createSpeechRenderer({tempRoot:'/tmp',files:{mkdtemp:async()=>'/tmp/private-speech',readFile:async()=>Buffer.from('RIFFtest'),rm:async folder=>removed.push(folder)},start:(file,args,options)=>{
 const child=new EventEmitter();child.kill=()=>child.emit('close',null);jobs.push({file,args,options,child});return child;
}});return {renderer,jobs,removed};}
test('renders bounded local WAV without playing or leaking a temporary path',async()=>{
 const {renderer,jobs,removed}=fixture();const result=renderer.render('สวัสดีค่ะ');await tick();
 assert.equal(jobs[0].file,'/usr/bin/say');assert.ok(jobs[0].args.includes('--file-format=WAVE'));assert.ok(jobs[0].args.includes('-o'));assert.equal(jobs[0].options.shell,false);
 jobs[0].child.emit('close',0);const output=await result;assert.equal(output.ok,true);assert.ok(output.audio);assert.deepEqual(removed,['/tmp/private-speech']);assert.equal(output.path,undefined);
});
test('cancelled synthesis is never returned as playable audio and always cleans up',async()=>{
 const {renderer,jobs,removed}=fixture();const pending=renderer.render('กำลังพูด');await tick();renderer.stop();
 assert.equal((await pending).cancelled,true);assert.equal(removed.length,1);assert.equal((await renderer.render('x'.repeat(501))).ok,false);assert.equal(jobs.length,1);
});
