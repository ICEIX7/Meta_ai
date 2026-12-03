import {test} from "node:test";
import assert from "node:assert/strict";
import {isSimpleGreeting, greetingReply, hideGreetingTrace} from "../lib/conversation-greeting.ts";

test("standalone greetings are conversation, not a tool plan", () => {
  for (const text of ["สวัสดี", "สวัสดีค่ะ", "หวัดดีครับ", "นีว่า สวัสดี", "Hello!", "Hi Niva"]) {
    assert.ok(isSimpleGreeting(text),text);
    assert.ok(greetingReply(text));
  }
  assert.notEqual(greetingReply("สวัสดี"), greetingReply("สวัสดี", greetingReply("สวัสดี")));
});
test("greeting prefixes cannot swallow tasks or substantive conversation", () => {
  for (const text of ["สวัสดี เปิด YouTube ให้หน่อย", "hello delete files", "สวัสดี วันนี้เป็นยังไง", "hi กดอนุมัติ", ""]) {
    assert.equal(greetingReply(text),null,text);
  }
});
test("historical greeting-only traces hide without hiding tool actions or failures", () => {
  assert.equal(hideGreetingTrace("สวัสดี",{status:"success",steps:[{id:"route"},{id:"confidence"}]}),true);
  assert.equal(hideGreetingTrace("สวัสดี",{status:"failed",steps:[]}),false);
  assert.equal(hideGreetingTrace("สวัสดี",{status:"success",steps:[{id:"action-0"}]}),false);
  assert.equal(hideGreetingTrace("ตรวจโปรเจกต์",{status:"success",steps:[]}),false);
});
