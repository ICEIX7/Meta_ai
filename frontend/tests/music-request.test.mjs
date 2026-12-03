import test from 'node:test';
import assert from 'node:assert/strict';
import {isGenericMusicRequest,isGenericMusicPlayback,stripMusicWakePrefix} from '../lib/music-request.ts';

test('generic playback authorizes picking music, search-only and negation do not',()=>{
 for(const command of ['เปิดเพลงให้หน่อย','นีว่า เปิดเพลง','play some music','ฟังเพลงหน่อย']) assert.equal(isGenericMusicPlayback(command),true,command);
 for(const command of ['หาเพลงให้หน่อย','ค้นหาเพลง','ไม่ต้องเปิดเพลง','อย่าเปิดเพลง','เปิดเพลงยังไง','เปิดเพลงแล้วส่งเมล'])assert.equal(isGenericMusicPlayback(command),false,command);
});

test('generic music search handles wake variants and politeness without a model',()=>{
 for(const command of ['นี่ว่าหาเพลงให้หน่อย','นี่ว่า หาเพลงให้หน่อย','นีว่าช่วยหาเพลงให้หน่อย','ช่วยนี่ว่าค้นหาเพลงให้หน่อย','ค้นหาเพลงให้หน่อย','เปิดเพลงให้หน่อย','play some music','find a song'])assert.equal(isGenericMusicRequest(command),true,command);
 assert.equal(stripMusicWakePrefix('นี่ว่าช่วยหาเพลง Lost Stars'),'หาเพลง Lost Stars');
});
test('named songs, explanations, cancellation and unrelated requests remain intact',()=>{
 for(const command of ['นี่ว่าหาเพลง Lost Stars ให้หน่อย','เพลงนี้หมายถึงอะไร','หาเพลงยังไง','หาเพลงให้หน่อยแล้วส่งข้อความ','ไม่ต้องหาเพลง','เปิด','ฟัง','ฉันชอบฟังเพลง'])assert.equal(isGenericMusicRequest(command),false,command);
});
test('repeated wake words are addresses, not a music search target',()=>{
 const prefix='นีว่า, นี่ว่า, NIVA, ไอ้นีว่า ';
 assert.equal(isGenericMusicRequest(prefix+'เปิดเพลง'),true);
 assert.equal(stripMusicWakePrefix(prefix+'เปิดเพลง Lost Stars'),'เปิดเพลง Lost Stars');
 for(const title of ['NIVA 123','นีว่า','1989','Please Please Please']) {
  assert.equal(stripMusicWakePrefix(prefix+'เปิดเพลง '+title),'เปิดเพลง '+title);
  assert.equal(isGenericMusicRequest(prefix+'เปิดเพลง '+title),false);
 }
 assert.equal(stripMusicWakePrefix('Nivana song'),'Nivana song');
});
