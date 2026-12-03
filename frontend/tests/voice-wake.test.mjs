import { test } from "node:test";
import assert from "node:assert/strict";
import { extractWakeCommand, resolveWakeCommand } from "../lib/voice-wake.ts";
import { voiceCaptureThreshold } from "../lib/voice-policy.ts";

test("wake-only always acknowledges rather than entering native inference", () => {
  for (const text of ["นีว่า", "นีว่า!", "นี่ว่า คะ", "นิวา", "นีวา", "นี่วา", "นี ว่า", "Niva!", "hey Niva", "นีว่าอยู่ไหม", "นี่ว่า นี่ว่า นี่ว่า นี่ว่า นี่ว่า นี่ว่า นี่ว่า", "NIVA NIVA!", "นีว่า นีว่า ค่ะ"]) {
    assert.equal(extractWakeCommand(text).detected, true, text);
    assert.equal(resolveWakeCommand(text, true), "", text);
    assert.equal(resolveWakeCommand(text, false), "", text);
  }
});
test("commands retain full words and followups need an open window", () => {
  for (const text of ["นีว่าเปิดเพลง", "Niva open Calculator", "นีว่าเก่งมาก"]) assert.equal(resolveWakeCommand(text, true), text);
  assert.equal(resolveWakeCommand("ลดเสียง", true), "ลดเสียง");
  assert.equal(resolveWakeCommand("ลดเสียง", false), "");
  assert.equal(extractWakeCommand("universe").detected, false);
});
test("soft speech remains capturable after elevated noise; silence is never speech", () => {
  assert.ok(voiceCaptureThreshold(0, false) > 0);
  assert.ok(voiceCaptureThreshold(0, false) < 0.0035);
  assert.ok(voiceCaptureThreshold(0.05, false) <= 0.006);
  assert.ok(voiceCaptureThreshold(0.05, true) < voiceCaptureThreshold(0.05, false));
  assert.ok(voiceCaptureThreshold(0.003, false) < 0.004);
  assert.ok(Number.isFinite(voiceCaptureThreshold(NaN, false)));
});
