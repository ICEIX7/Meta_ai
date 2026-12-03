import test from 'node:test';
import assert from 'node:assert/strict';
import {isLeisureIdeaRequest} from '../lib/leisure-idea.ts';
test('vague leisure requests change topic rather than filling a pending music choice',()=>{
 for(const text of ['หาอะไรเล่นดีกว่า ไม่เรอตัวเบอร์','หาอะไรเล่นดีกว่า','นี่ว่าหาอะไรทำดี','หาอะไรดูหน่อย','find something fun to do'])assert.equal(isLeisureIdeaRequest(text),true,text);
});
test('explicit searches, named music and actionable requests retain existing routes',()=>{
 for(const text of ['ค้นหาเกมเล่นใน Google','หาอะไรเล่นใน Google','หา valorant ให้หน่อย','หาเพลง Lost Stars ให้หน่อย','หาอะไรเล่นแล้วเปิด YouTube','หาอะไรทำแล้วส่งไฟล์'])assert.equal(isLeisureIdeaRequest(text),false,text);
});
