import test from 'node:test';
import assert from 'node:assert/strict';
import { extractKnownSiteFromSentence, hasExplicitNavigationRequest } from '../lib/site-command.ts';
import { shouldIgnoreUnaddressedVoice } from '../lib/voice-policy.ts';

test('ambient sentence and substrings are not website commands', () => {
  for (const text of ["Suthai, I got a rule. I'm not going to be a rule.","I'm not going to open Instagram",'I got something','going to work','the github page is open','ไม่ต้องเปิด ig','openly discussing ig']) {
    assert.equal(extractKnownSiteFromSentence(text),'',text);
    assert.equal(hasExplicitNavigationRequest(text),false,text);
  }
  for (const [text,site] of [['เปิด ig','instagram'],['open Instagram','instagram'],['go to github','github'],['นีว่า ช่วยเปิดยูทูปหน่อย','youtube'],['could you open Google Maps','google maps']]) {
    assert.equal(extractKnownSiteFromSentence(text),site,text);
  }
});

test('uncorroborated ambient English never becomes automatic typing', () => {
  const evidence={text:"Suthai, I got a rule. I'm not going to be a rule.",candidates:[{provider:'whisper',text:'English speech'}]};
  assert.equal(shouldIgnoreUnaddressedVoice(evidence,false,false),true);
  assert.equal(shouldIgnoreUnaddressedVoice(evidence,true,false),false);
  assert.equal(shouldIgnoreUnaddressedVoice(evidence,false,true),false);
  assert.equal(shouldIgnoreUnaddressedVoice({...evidence,agreement:.5,candidates:[...evidence.candidates,{provider:'typhoon',text:'other speech'}]},false,false),true);
  // Decoder agreement proves words, not that the speaker addressed NIVA.
  assert.equal(shouldIgnoreUnaddressedVoice({...evidence,agreement:1,candidates:[...evidence.candidates,{provider:'typhoon',text:'English speech'}]},false,false),true);
  assert.equal(shouldIgnoreUnaddressedVoice({text:'ค่ะ'},false,false),true);
  assert.equal(shouldIgnoreUnaddressedVoice({text:'30'},false,false),true);
});

test('Thai media speech cannot use a follow-up window as proof of addressing NIVA', () => {
 const evidence={text:'ในโอกาสครบรอบสิบปี เรามอบสิทธิ์ใช้งานแพ็กเกจพรีเมียมฟรี',vad:{verified:true,speech:true},confidence:.99};
 assert.equal(shouldIgnoreUnaddressedVoice(evidence,false,false,true),true);
 assert.equal(shouldIgnoreUnaddressedVoice(evidence,true,false,true),false);
 assert.equal(shouldIgnoreUnaddressedVoice(evidence,false,true,true),false);
 assert.equal(shouldIgnoreUnaddressedVoice({text:'แล้วเรื่องเมื่อกี้ล่ะ'},true,false,false),false);
});
