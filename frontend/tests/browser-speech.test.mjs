import test from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import vm from 'node:vm';
import ts from 'typescript';

function playback() {
  const source = readFileSync(new URL('../lib/browser-speech.ts', import.meta.url), 'utf8');
  const functions = source.slice(source.indexOf('export function speakAssistantReply('), source.indexOf('export function humanizeSpeechText(')).replace('export function', 'function');
  const pending = [], timers = [];
  const synthesis = { cancel() {}, getVoices: () => [], speak: (utterance) => pending.push(utterance) };
  const context = vm.createContext({
    window: { speechSynthesis: synthesis, setTimeout: (callback) => timers.push(callback) },
    SpeechSynthesisUtterance: class { constructor(text) { this.text = text; } },
    humanizeSpeechText: (text) => text,
    splitSpeechIntoChunks: (text) => text.split('|'),
    pickNaturalVoice: () => ({name:'Kanya',lang:'th-TH',localService:true}),
    speechPauseFor: () => 0,
  });
  vm.runInContext(ts.transpileModule(functions, { compilerOptions: { target: ts.ScriptTarget.ES2022 } }).outputText, context);
  return { pending, timers, context, synthesis };
}

test('local speech completes only after every chunk ends', () => {
  const { pending, timers, context } = playback();
  let finished = 0;
  context.speakAssistantReply('first|second', true, () => finished++);
  assert.equal(finished, 0);
  pending.shift().onend(); timers.shift()();
  assert.equal(finished, 0);
  pending.shift().onend(); timers.shift()();
  assert.equal(finished, 1);
});

test('missing local voice never silently uses a remote default', () => {
  const {pending, context} = playback();
  context.pickNaturalVoice = () => null;
  assert.throws(() => context.speakAssistantReply('hello', true), /เสียงอ่าน/);
  assert.equal(pending.length, 0);
});

test('cancelled generations never start another chunk or complete the new playback', () => {
  const { pending, timers, context } = playback();
  let current = true, finished = 0;
  context.speakAssistantReply('first|second', true, () => finished++, () => current);
  pending.shift().onend(); current = false; timers.shift()();
  assert.equal(pending.length, 0);
  assert.equal(finished, 0);
});

test('speech errors and missing synthesis release the completion guard', () => {
  const { pending, context } = playback();
  let finished = 0;
  context.speakAssistantReply('first|second', true, () => finished++);
  pending.shift().onerror();
  assert.equal(finished, 1);
  assert.equal(pending.length, 0);
  delete context.window.speechSynthesis;
  context.speakAssistantReply('first', true, () => finished++);
  assert.equal(finished, 2);
});
