import test from 'node:test';
import assert from 'node:assert/strict';
import { askLocalQwen } from './ask-local-qwen.mjs';

test('Qwen helper contacts only the loopback API and returns advice, not executed commands', async () => {
  const answer = await askLocalQwen('Review this idea', 'qwen3:8b', async (url, options) => {
    assert.equal(url, 'http://127.0.0.1:11434/api/chat');
    const body = JSON.parse(options.body);
    assert.equal(body.stream, false);
    assert.match(body.messages[0].content, /never claim execution/);
    return { ok: true, json: async () => ({ message: { content: 'Run no commands automatically' } }) };
  });
  assert.equal(answer, 'Run no commands automatically');
});

test('invalid input and unrelated model names never reach the server', async () => {
  const unexpected = () => assert.fail('Network must not be called');
  await assert.rejects(askLocalQwen('', 'qwen3:8b', unexpected));
  await assert.rejects(askLocalQwen('task', 'other/model', unexpected));
});
