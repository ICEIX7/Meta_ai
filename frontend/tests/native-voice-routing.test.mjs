import {test} from "node:test";
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";

test("main voice uses ASR then text dispatch and TTS, never native audio inference", () => {
  const source = readFileSync(new URL("../components/dashboard/panels/ChatPanel.tsx", import.meta.url), "utf8");
  for (const call of [/nativeVoiceClientRef/, /processNativeVoice\(/, /new SpeechRecognition\(/, /\bbridge\.speak\(/]) assert.doesNotMatch(source, call);
  assert.match(source, /transcribeVoice\(audio/);
  assert.match(source, /speakAssistantReply\(cleanText/);
  assert.match(source, /submitSpokenCommand\(text, undefined, false, result\.voice_context_id\)/);
  assert.match(source, /voice_context_id: voiceInput \? voiceContextId : undefined/);
  const capture = source.slice(source.indexOf("async function transcribeFallbackAudio"), source.indexOf("function startVoiceActivityMonitor"));
  const acknowledgementStart = capture.indexOf('if (wake.detected && !wake.command)');
  const acknowledgement = capture.slice(acknowledgementStart, capture.indexOf('const engaged', acknowledgementStart));
  assert.match(acknowledgement, /speakWithGuard\(WAKE_ACKNOWLEDGEMENT\)/);
  assert.doesNotMatch(acknowledgement, /submitSpokenCommand|sendCommand|autoSend/);
  assert.match(source, /bridge\.speakLocal\(cleanText\)/);
});

test("unverified microphone audio never displays the conversation thinking bubble or queues ambient clips", () => {
  const source = readFileSync(new URL("../components/dashboard/panels/ChatPanel.tsx", import.meta.url), "utf8");
  assert.match(source, /sending && responseDraft \?/);
  assert.match(source, /: sending \? <NivaTypingIndicator executing=\{executingClientActions\} \/> : null/);
  assert.doesNotMatch(source, /sending \|\| nativeVoiceBusy \? <NivaTypingIndicator/);
  assert.match(source, /if \(asrBusyRef\.current && !speaking\) \{[\s\S]*?resetCapture\(\);[\s\S]*?pendingCapture = null;[\s\S]*?return;/);
  const capture = source.slice(source.indexOf("async function transcribeFallbackAudio"), source.indexOf("function startVoiceActivityMonitor"));
  assert.doesNotMatch(capture, /asrQueuedAudioRef\.current = \{audio/);
  assert.match(capture, /finally \{[\s\S]*setVoiceActivityState\("idle"\)/);
  assert.match(capture, /stage:"asr.decision"/);
  assert.match(capture, /ได้ยิน: \$\{text.slice/);
});
