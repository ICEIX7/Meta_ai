import test from 'node:test';
import assert from 'node:assert/strict';
import { canApplyCommandResult } from '../lib/command-scope.ts';

test('a delayed result cannot change another chat, even before the chat effect runs', () => {
  const origin = { chatId: 'a', epoch: 1 };
  assert.equal(canApplyCommandResult(origin, { chatId: 'a', epoch: 1 }), true);
  assert.equal(canApplyCommandResult(origin, { chatId: 'b', epoch: 1 }), false);
  assert.equal(canApplyCommandResult(origin, { chatId: 'a', epoch: 2 }), false);
});
