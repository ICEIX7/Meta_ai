import test from "node:test";
import assert from "node:assert/strict";
import { NativeVoiceClient, voiceTranscript } from "../lib/native-voice-client.ts";

test("voice bubbles use transcription, never generated replies or interpreted commands", () => {
  assert.equal(voiceTranscript({transcript:"เปิดเพลง Lost Stars 2",text:"เปิดแล้วค่ะ",command:"play_media"}), "เปิดเพลง Lost Stars 2");
  assert.equal(voiceTranscript({text:"สวัสดีค่ะ"}), "");
  assert.equal(voiceTranscript({}, "คำที่ได้ยิน"), "คำที่ได้ยิน");
});

test("slow voice is aborted and its owned worker is stopped", async () => {
  const original = { fetch: globalThis.fetch, window: globalThis.window, setTimeout: globalThis.setTimeout, clearTimeout: globalThis.clearTimeout };
  let expire, stopped = 0, cleared = false;
  globalThis.window = {sessionStorage:{getItem:()=>"paired-test"}};
  globalThis.setTimeout = (callback, delay) => { assert.equal(delay, 190000); expire = callback; return 123; };
  globalThis.clearTimeout = () => { cleared = true; };
  globalThis.fetch = async (url, init) => {
    if (url.endsWith("/turn")) return new Promise((resolve, reject) => {
      init.signal.addEventListener("abort", () => reject(new Error("aborted")), {once:true});
      queueMicrotask(() => expire());
    });
    if (url.endsWith("/stop")) stopped++;
    return {ok:true,json:async()=>url.endsWith("/status")?{available:true}:{session:"owned"}};
  };
  try {
    await assert.rejects(new NativeVoiceClient().turn(new Blob(["audio"]), ""), /นานเกินไป/);
    assert.equal(stopped, 1);
    assert.equal(cleared, true);
  } finally { Object.assign(globalThis, original); }
});

test("native handoff preserves audio, bounded chat reference and never calls command APIs", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  const calls = [];
  globalThis.window = { sessionStorage: { getItem: () => "paired-test" } };
  globalThis.fetch = async (url, init) => {
    calls.push({ url, init });
    let data = { ok: true };
    if (url.endsWith("/status")) data = { available: true };
    if (url.endsWith("/start")) data = { session: "owned" };
    if (url.endsWith("/turn")) {
      const input = JSON.parse(init.body);
      assert.equal(atob(input.audio_base64), "test audio"); assert.equal(input.context.length, 2000);
      data = { status: "ok", kind: "command", command: "หยุดเพลง", requires_dispatch: true };
    }
    return { ok: true, json: async () => data };
  };
  try {
    const client = new NativeVoiceClient();
    const result = await client.turn(new Blob(["test audio"]), "x".repeat(7000));
    assert.equal(result.command, "หยุดเพลง");
    await client.close();
    assert.ok(calls.every(({ url }) => url.includes("/runtime/native-chat/")));
    assert.equal(calls.filter(({ url }) => url.endsWith("/stop")).length, 1);
    assert.ok(calls.every(({ init }) => init.headers["X-NIVA-API-Token"] === "paired-test"));
  } finally { globalThis.fetch = previousFetch; globalThis.window = previousWindow; }
});

test("closing a late native turn prevents a returned command from reaching caller", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  globalThis.window = { sessionStorage: { getItem: () => "paired-test" } };
  let deliver, received;
  const pending = new Promise(resolve => { received = resolve; });
  globalThis.fetch = async (url) => {
    if (url.endsWith("/turn")) { received(); return new Promise(resolve => { deliver = resolve; }); }
    return { ok: true, json: async () => url.endsWith("/status") ? { available: true } : { session: "owned" } };
  };
  try {
    const client = new NativeVoiceClient();
    const reply = client.turn(new Blob(["audio"]), "");
    const rejected = assert.rejects(reply, /ยกเลิก/);
    await pending; await client.close();
    deliver({ ok: true, json: async () => ({ status: "ok", kind: "command", command: "เปิด Chrome" }) });
    await rejected;
  } finally { globalThis.fetch = previousFetch; globalThis.window = previousWindow; }
});

test("new result voice never accepts a model-rewritten tool result", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  globalThis.window = {sessionStorage:{getItem:()=>"paired-test"}};
  globalThis.fetch = async url => ({ok:true,json:async()=>url.endsWith("/start")?{session:"owned"}:
    {status:"ok",text:"แต่งผลสำเร็จเอง",audio_base64:"audio"}});
  try {
    const client = new NativeVoiceClient();
    await assert.rejects(client.render("ยังยืนยันไม่ได้ค่ะ"), /ยืนยันเสียง/);
    await client.close();
  } finally {globalThis.fetch=previousFetch;globalThis.window=previousWindow;}
});

test("closing during readiness check never starts a new worker", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  let ready, entered;
  const waiting = new Promise(resolve => { entered = resolve; });
  const calls = [];
  globalThis.window = {sessionStorage:{getItem:()=>"paired-test"}};
  globalThis.fetch = async url => {
    calls.push(url); entered();
    return new Promise(resolve => {ready = resolve;});
  };
  try {
    const client = new NativeVoiceClient();
    const turn = client.turn(new Blob(["audio"]), "");
    const rejected = assert.rejects(turn, /ยกเลิก/);
    await waiting; await client.close();
    ready({ok:true,json:async()=>({available:true})});
    await rejected;
    assert.equal(calls.length, 1);
    assert.ok(calls[0].endsWith("/status"));
  } finally {globalThis.fetch=previousFetch;globalThis.window=previousWindow;}
});

test("temporary unavailable status is rechecked on the next explicit turn", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  let checks = 0;
  globalThis.window = {sessionStorage:{getItem:()=>"paired-test"}};
  globalThis.fetch = async url => ({ok:true,json:async()=> url.endsWith("/status")
    ? {available:++checks > 1} : url.endsWith("/start") ? {session:"owned"} : {status:"ignored"}});
  try {
    const client = new NativeVoiceClient();
    assert.equal(await client.turn(new Blob(["audio"]), ""), null);
    assert.equal((await client.turn(new Blob(["audio"]), "")).status, "ignored");
    assert.equal(checks, 2);
    await client.close();
  } finally {globalThis.fetch=previousFetch;globalThis.window=previousWindow;}
});

test("failed narration stops its worker and a subsequent narration can recover", async () => {
  const previousFetch = globalThis.fetch, previousWindow = globalThis.window;
  let starts = 0, stops = 0, renders = 0;
  globalThis.window = {sessionStorage:{getItem:()=>"paired-test"}};
  globalThis.fetch = async url => {
    if (url.endsWith("/start")) return {ok:true,json:async()=>({session:`owned-${++starts}`})};
    if (url.endsWith("/stop")) stops++;
    if (url.endsWith("/render")) {
      if (++renders === 1) throw new Error("offline");
      return {ok:true,json:async()=>({status:"ok",text:"สวัสดีค่ะ",audio_base64:"wav"})};
    }
    return {ok:true,json:async()=>({ok:true})};
  };
  try {
    const client = new NativeVoiceClient();
    await assert.rejects(client.render("สวัสดีค่ะ"), /offline/);
    assert.equal(stops, 1);
    assert.equal((await client.render("สวัสดีค่ะ")).status, "ok");
    assert.equal(starts, 2);
    await client.close();
  } finally {globalThis.fetch=previousFetch;globalThis.window=previousWindow;}
});
