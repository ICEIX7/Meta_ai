import { test } from "node:test";
import assert from "node:assert/strict";
import { isLoopbackInput, preferredMicrophoneDevice, protectMicrophoneInput } from "../lib/microphone-input.ts";

test("system loopback devices cannot become command microphones", async () => {
  for (const label of ["BlackHole 2ch", "Loopback Audio", "Stereo Mix", "VB-Cable"]) {
    assert.equal(isLoopbackInput(label), true);
    await assert.rejects(protectMicrophoneInput({label,applyConstraints:async()=>{throw new Error('must not run');}}));
  }
  assert.equal(isLoopbackInput("MacBook Microphone"), false);
});

test("physical built-in microphone is preferred over system and aggregate capture", () => {
  const selected = preferredMicrophoneDevice([
    {kind:"audioinput",deviceId:"system",label:"System Capture"},
    {kind:"audioinput",deviceId:"aggregate",label:"Aggregate Device"},
    {kind:"audioinput",deviceId:"usb",label:"USB Microphone"},
    {kind:"audioinput",deviceId:"built-in",label:"MacBook Air Microphone"},
  ]);
  assert.equal(selected?.deviceId,"built-in");
});
test("all-playback cancellation falls back to standard echo cancellation", async () => {
  const requests = [];
  await protectMicrophoneInput({label:"MacBook Microphone",applyConstraints:async value=>{
    requests.push(value); if (requests.length === 1) throw new Error("unsupported");
  }});
  assert.deepEqual(requests,[{echoCancellation:{exact:"all"}},{echoCancellation:true}]);
});

test('browser settings are read back, never acoustic certification', async () => {
  const result = await protectMicrophoneInput({label:'MacBook Microphone', applyConstraints:async()=>{},
    getSettings:()=>({echoCancellation:false, noiseSuppression:true, autoGainControl:true})});
  assert.equal(result.echoCancellationReported,false);
  assert.equal(result.noiseSuppressionReported,true);
  assert.equal(result.acousticVerification,'not_tested');
});
