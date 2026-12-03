import test from "node:test";
import assert from "node:assert/strict";
import { conversationHistory } from "../lib/conversation-history.ts";

test("preserves a long latest answer for short follow-up requests", () => {
  const source = "LLM คือโมเดลภาษา\n" + "เนื้อหาเกี่ยวกับการเรียนรู้และการสร้างข้อความ\n".repeat(80) + "ข้อจำกัด: อาจตอบผิดได้";
  const result = conversationHistory([
    { role: "user", content: "เปิดเพลง illSlick" }, { role: "assistant", content: "เปิดเพลงแล้ว" },
    { role: "user", content: "LLM คืออะไร" }, { role: "assistant", content: source },
    { role: "system", content: "แบตเตอรี่ 69 เปอร์เซ็นต์" },
  ]);
  assert.equal(result.at(-1).content, source);
  assert.equal(result.some(turn => turn.role === "system"), false);
});

test("bounds total history while retaining the latest answer's start and caveats", () => {
  const turns = Array.from({ length: 24 }, (_, index) => ({ role: index % 2 ? "assistant" : "user", content: "start" + "x".repeat(20000) + "important caveat" }));
  const result = conversationHistory(turns);
  assert.ok(result.length <= 24);
  assert.ok(result.reduce((sum, turn) => sum + turn.content.length, 0) <= 18000);
  assert.ok(result.at(-1).content.startsWith("start"));
  assert.ok(result.at(-1).content.endsWith("important caveat"));
});

test("retains earlier preferences across twelve short exchanges in this chat only", () => {
  const turns = Array.from({length:24}, (_,index)=>({role:index%2?'assistant':'user',content:index===0?'ชอบคุยเรื่องดนตรี':'ข้อความ '+index}));
  assert.equal(conversationHistory(turns).length, 24);
  assert.equal(conversationHistory(turns)[0].content, 'ชอบคุยเรื่องดนตรี');
  assert.deepEqual(conversationHistory([]), []);
});

test("cleans attachment payloads before constructing dialogue", () => {
  const result = conversationHistory([{ role: "assistant", content: "answer [payload]" }], text => text.replace("[payload]", ""));
  assert.deepEqual(result, [{ role: "assistant", content: "answer" }]);
});
