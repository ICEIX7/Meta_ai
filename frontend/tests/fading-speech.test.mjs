import test from 'node:test';
import assert from 'node:assert/strict';
import {FadingSpeech,splitNarration} from '../lib/fading-speech.ts';
const tick=()=>new Promise(resolve=>setTimeout(resolve,0));
function fixture(prepare=async()=>({ok:true,audio:'UklGRg=='})){
 const sources=[],ramps=[];
 const context={state:'running',currentTime:10,destination:{},resume:async()=>{},close:async()=>{},decodeAudioData:async()=>({}),
  createBufferSource:()=>{const source={connect:()=>{},disconnect:()=>{},start:()=>{},stop:at=>{source.stoppedAt=at;source.onended?.();},onended:null};sources.push(source);return source;},
  createGain:()=>({connect:()=>{},disconnect:()=>{},gain:{value:1,cancelScheduledValues:()=>{},setValueAtTime:()=>{},linearRampToValueAtTime:(value,at)=>ramps.push({value,at})}})};
 return {player:new FadingSpeech(prepare,()=>context),sources,ramps};
}
test('interruption ramps only its audio gain to zero over 160ms and returns cancelled',async()=>{
 const {player,sources,ramps}=fixture();const pending=player.speak('นีว่ากำลังอธิบาย');await tick();player.stop(true);
 assert.deepEqual(ramps,[{value:0,at:10.16}]);assert.equal(sources[0].stoppedAt,10.16);assert.equal((await pending).cancelled,true);player.close();
});
test('late synthesis after stopping never starts another source',async()=>{
 let finish;const {player,sources}=fixture(()=>new Promise(resolve=>{finish=resolve;}));
 const pending=player.speak('เก่า');await tick();player.stop(true);finish({ok:true,audio:'UklGRg=='});
 assert.equal((await pending).cancelled,true);assert.equal(sources.length,0);player.close();
});
test('playback completion, not synthesis completion, marks text heard',async()=>{
 const {player,sources}=fixture();const heard=[];let done=false;
 const pending=player.speak('ข้อความที่ต้องเล่นก่อน',text=>heard.push(text)).then(result=>{done=true;return result;});await tick();assert.equal(done,false);assert.equal(heard.length,0);
 sources[0].onended();assert.equal((await pending).ok,true);assert.deepEqual(heard,['ข้อความที่ต้องเล่นก่อน']);player.close();
});
test('chunks preserve words and digits with a bounded per-render payload',()=>{
 const text=('นีว่า อ่าน ESP32 port 0012 เวลา 15:30. ').repeat(25),chunks=splitNarration(text);
 assert.equal(chunks.join(''),text);assert.ok(chunks.every(chunk=>chunk.length<=500));assert.ok(chunks.length>1);
});

test('start acknowledgment fires at playback, never at synthesis or after a failed render',async()=>{
 const {player,sources}=fixture();let starts=0;
 const pending=player.speak('ทักทาย',()=>{},()=>{starts++;});
 assert.equal(starts,0);await tick();assert.equal(starts,1);
 sources[0].onended();await pending;assert.equal(starts,1);player.close();
 const failed=fixture(async()=>({ok:false}));
 await assert.rejects(failed.player.speak('ทักทาย',()=>{},()=>{starts++;}));
 assert.equal(starts,1);failed.player.close();
});
