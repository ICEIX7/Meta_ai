import test from 'node:test';
import assert from 'node:assert/strict';
import { selectionForChat } from '../lib/context-selection.ts';

test('source selections do not carry into another chat', () => {
  const first = selectionForChat({}, 'a');
  first.editor = false;
  assert.equal(selectionForChat({}, 'b').editor, true);
  assert.equal(selectionForChat({a: first}, 'a').editor, false);
  assert.equal(selectionForChat({a: first}, 'b').link, false);
});
