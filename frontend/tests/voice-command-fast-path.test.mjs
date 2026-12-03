import test from "node:test";
import assert from "node:assert/strict";
import { isFastVoiceCommand } from "../lib/voice-command-fast-path.ts";

test("short work and media commands skip the large audio model", () => {
  assert.equal(isFastVoiceCommand('นี่ว่าหาเพลงให้หน่อย'),true);
  assert.equal(isFastVoiceCommand('ค้นหาเพลง Lost Stars'),true);
  assert.equal(isFastVoiceCommand('หาเพลงนี้ยังไง'),false);
  for (const text of ["เปิดเครื่องคิดเลข", "หยุดเพลงให้หน่อย", "ช่วยเล่น Lost Stars", "ปรับเสียง 30", "ตั้งเตือนกินยาตอนสองทุ่ม", "open Calculator", "pause music", "ตรวจ code ให้หน่อย"]) assert.equal(isFastVoiceCommand(text), true, text);
  assert.equal(isFastVoiceCommand("30", true), true);
  assert.equal(isFastVoiceCommand("นีว่า ลดเสียงทั้งเครื่องลง 30 เปอร์เซ็นต์"), true);
  assert.equal(isFastVoiceCommand("นี่ว่าหยุดเพลงให้หน่อย"), true);
});
test("conversation and descriptive questions never trigger a fast command", () => {
  for (const text of ["สวัสดี", "เพลงนี้หมายถึงอะไร", "ทำไมมันหยุดเพลง", "ฉันชอบฟังเพลง", "30", "วิธีเปิดเครื่องคิดเลขทำยังไง"]) assert.equal(isFastVoiceCommand(text), false, text);
});

test('track commands including incidental Test words are fast media commands',()=>{
 for(const text of ['เปลี่ยนเพลงหน้านะครับ น้อง Test merna','เปลี่ยนเพลงหน้าจะครับ น้อง Test merna','ข้ามเพลงให้หน่อย','เพลงถัดไป','เพลงก่อนหน้า','next song','previous track'])assert.equal(isFastVoiceCommand(text),true,text);
 assert.equal(isFastVoiceCommand('เพลงถัดไปคืออะไร'),false);
});

test('other or new song wording is a transport command, not a song title',()=>{
 for(const command of ['เปลี่ยนเพลงอื่น','เอาเพลงใหม่','เปิดเพลงแล้วเปลี่ยนเพลงอื่น','เปิดเพลงและเปลี่ยนเพลงอื่น']) {
  assert.equal(isFastVoiceCommand(command),true,command);
 }
});
