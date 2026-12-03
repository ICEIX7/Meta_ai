const {test}=require('node:test');
const assert=require('node:assert/strict');
const {controlDisplay}=require('./display-control');
test('uses only bounded display commands, never system sleep or shell interpolation',async()=>{
 const calls=[];const run=async(...args)=>calls.push(args);
 assert.equal((await controlDisplay('sleep',run,'darwin')).ok,true);
 assert.deepEqual(calls[0],['/usr/bin/pmset',['displaysleepnow'],{timeout:5000}]);
 const wake=await controlDisplay('wake',run,'darwin');assert.equal(wake.ok,true);assert.equal(wake.verified,false);
 assert.deepEqual(calls[1],['/usr/bin/caffeinate',['-u','-t','1'],{timeout:5000}]);
 assert.equal((await controlDisplay('sleepnow',run,'darwin')).ok,false);
 assert.equal((await controlDisplay('wake; bad',run,'darwin')).ok,false);
 assert.equal((await controlDisplay('wake',run,'linux')).ok,false);assert.equal(calls.length,2);
});
test('OS command failures do not claim display changed',async()=>{
 assert.equal((await controlDisplay('sleep',async()=>{throw Error('denied');},'darwin')).ok,false);
});
test('background lifecycle permits display sleep and preserves quit/microphone controls',()=>{
 const fs=require('node:fs');const text=fs.readFileSync(require.resolve('./main.js'),'utf8');
 assert.match(text,/powerSaveBlocker.start\("prevent-app-suspension"\)/);
 assert.match(text,/backgroundThrottling: false/);
 assert.match(text,/tray\.setTitle\(backgroundAssistantEnabled \? " NIVA" : " NIVA off"\)/);
 assert.match(text,/win\.hide\(\)/);
 assert.match(text,/configureLaunchAgent\(\{ enabled: openAtLoginEnabled/);
 assert.match(text,/process\.argv\.includes\("--background"\)/);
 assert.match(text,/show: !startHidden/);
 assert.match(text,/if \(process\.argv\.includes\("--background"\)\) return/);
 assert.match(text,/allowed:\(\)=>backgroundAssistantEnabled/);
 assert.doesNotMatch(text,/allowed:\(\)=>[^\n]*mainWindow\.isVisible\(\)/);
 assert.match(text,/getLoginItemSettings\(\)/);
 assert.match(text,/powerSaveBlocker.stop\(backgroundBlockerId\)/);
});
