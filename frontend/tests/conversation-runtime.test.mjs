import test from "node:test";
import assert from "node:assert/strict";
import { ConversationWorkQueue, canInterruptReply } from "../lib/conversation-runtime.ts";

const tick = () => new Promise(resolve => setTimeout(resolve, 0));
const task = (id, text = id, scope = "chat:1", at = Date.now()) => ({ id, text, scope, at });

test("keeps spoken work ordered while the previous worker is running", async () => {
  const ran = []; let finish;
  const queue = new ConversationWorkQueue({ scope: () => "chat:1", busy: () => false, status: () => {},
    execute: async text => { ran.push(text); if (text === "first") await new Promise(resolve => { finish = resolve; }); } });
  assert.equal(queue.enqueue(task("first")), "accepted");
  queue.enqueue(task("second")); queue.enqueue(task("third"));
  assert.deepEqual(ran, ["first"]);
  assert.equal(queue.enqueue(task("second")), "duplicate");
  finish(); await tick();
  assert.deepEqual(ran, ["first", "second", "third"]);
  queue.dispose();
});

test("bounded queue clears on chat change without cancelling a running tool", async () => {
  let scope = "chat:1", finish; const ran = [];
  const queue = new ConversationWorkQueue({ scope: () => scope, busy: () => false, status: () => {},
    execute: async text => { ran.push(text); await new Promise(resolve => { finish = resolve; }); } });
  queue.enqueue(task("first"));
  for (const id of ["two", "three", "four"]) assert.equal(queue.enqueue(task(id)), "accepted");
  assert.equal(queue.enqueue(task("overflow")), "full");
  scope = "chat:2"; queue.clear(); finish(); await tick();
  assert.deepEqual(ran, ["first"]);
  assert.equal(queue.enqueue(task("old-chat")), "stale");
  queue.dispose();
});

test("does not execute expired speech after waiting for an existing command", async () => {
  let now = 0; const ran = [], statuses = [];
  const queue = new ConversationWorkQueue({ scope: () => "chat:1", busy: () => true, now: () => now,
    execute: async text => { ran.push(text); }, status: text => statuses.push(text) });
  queue.enqueue(task("waiting", "waiting", "chat:1", 0));
  now = 31000;
  await new Promise(resolve => setTimeout(resolve, 120));
  assert.deepEqual(ran, []); assert.ok(statuses.some(text => text.includes("หมดเวลา")));
  queue.dispose();
});

test("disposal wakes a waiting worker and prevents future tasks", async () => {
  const ran = [];
  const queue = new ConversationWorkQueue({ scope: () => "chat:1", busy: () => true, status: () => {}, execute: async text => { ran.push(text); } });
  queue.enqueue(task("waiting")); queue.dispose(); await tick();
  assert.deepEqual(ran, []); assert.equal(queue.enqueue(task("new")), "stale");
});

test("interruption requires verified addressed speech and current playback, never echo", () => {
  const safe = { accepted: true, verifiedSpeech: true, overlapping: false, echo: false, addressed: true,
    stopRequested: false, sameScope: true, samePlayback: true };
  assert.equal(canInterruptReply(safe), true);
  for (const [key, value] of Object.entries({ accepted: false, verifiedSpeech: false, overlapping: true,
    echo: true, addressed: false, sameScope: false, samePlayback: false })) {
    assert.equal(canInterruptReply({ ...safe, [key]: value }), false, key);
  }
  assert.equal(canInterruptReply({ ...safe, addressed: false, stopRequested: true }), true);
});

test('replanning drops pending old commands without replaying or cancelling the active effect',async()=>{
 const ran=[];let finish;
 const queue=new ConversationWorkQueue({scope:()=> 'chat:1',busy:()=>false,status:()=>{},execute:async text=>{ran.push(text);if(text==='active')await new Promise(resolve=>{finish=resolve;});}});
 queue.enqueue(task('active'));queue.enqueue(task('obsolete-next'));
 queue.clear();queue.enqueue(task('correction'));assert.deepEqual(ran,['active']);
 finish();await tick();assert.deepEqual(ran,['active','correction']);queue.dispose();
});
