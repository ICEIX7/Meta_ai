import test from 'node:test';
import assert from 'node:assert/strict';
import { inventoryIsFresh } from '../lib/context-inventory.ts';
import { selectionForChat } from '../lib/context-selection.ts';

test('automatic context includes app inventory by default without asserting task relevance', () => {
  const selection = selectionForChat({}, 'new-chat');
  assert.equal(selection.inventory, true);
  assert.equal(selection.link, false);
});

test('inventory is current only within its bounded observation window', () => {
  const now = Date.now();
  assert.equal(inventoryIsFresh({available: true, observedAt: new Date(now - 15000).toISOString()}, now), true);
  for (const value of [null, {available: false}, {available: true}, {available: true, observedAt: 'invalid'},
    {available: true, observedAt: new Date(now + 1000).toISOString()},
    {available: true, observedAt: new Date(now - 30001).toISOString()}]) {
    assert.equal(inventoryIsFresh(value, now), false);
  }
});
