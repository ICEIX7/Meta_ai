import test from 'node:test';
import assert from 'node:assert/strict';
import {parseDisplayCommand} from '../lib/display-command.ts';
test('short Thai screen commands are explicit and do not target apps, tabs or power',()=>{
 for(const text of ['ปิดจอ','ดับหน้าจอ','นีว่า ปิดหน้าจอให้หน่อย','ช่วยพักจอ'])assert.equal(parseDisplayCommand(text),'sleep',text);
 for(const text of ['เปิดจอ','ปลุกหน้าจอ','Niva เปิดหน้าจอครับ'])assert.equal(parseDisplayCommand(text),'wake',text);
 for(const text of ['ปิดเครื่อง','เปิดโปรแกรม','ปิดแท็บ','อย่าปิดจอ','ถ้าปิดจอจะเกิดอะไรขึ้น','ปิดจอแล้วลบไฟล์'])assert.equal(parseDisplayCommand(text),null,text);
});
