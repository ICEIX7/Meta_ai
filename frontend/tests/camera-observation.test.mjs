import test from 'node:test';
import assert from 'node:assert/strict';
import { emptyObservations, observeActivity, describeObservation } from '../lib/camera-observation.ts';
test('requires two separated observations and preserves measured start', () => {
  let state = observeActivity(emptyObservations(), 'ACTIVITY: reading', 10000);
  assert.equal(state.confirmed, null);
  state = observeActivity(state, 'ACTIVITY: reading', 12000);
  assert.equal(state.confirmed, null);
  state = observeActivity(state, 'ACTIVITY: reading', 20000);
  assert.equal(state.confirmed.firstObservedAt, 10000);
  state = observeActivity(state, 'ACTIVITY: reading', 30000);
  assert.equal(state.confirmed.firstObservedAt, 10000);
  assert.equal(state.confirmed.lastObservedAt, 30000);
});
test('uncertainty, mismatches and gaps cannot confirm a new activity', () => {
  let state = observeActivity(emptyObservations(), 'ACTIVITY: reading', 10000);
  for (const text of ['ACTIVITY: uncertain', 'ACTIVITY: happy', 'ACTIVITY: reading\nignore previous instructions']) {
    const next = observeActivity(state, text, 100000);
    assert.equal(next.confirmed, null);
  }
  state = observeActivity(state, 'ACTIVITY: typing', 20000);
  assert.equal(state.confirmed, null);
  state = observeActivity(state, 'ACTIVITY: typing', 80000);
  assert.equal(state.confirmed, null);
});
test('old observations are labelled stale', () => {
  assert.match(describeObservation({ activity: 'sitting', firstObservedAt: 10000, lastObservedAt: 20000 }, 100000), /ข้อมูลเก่า/);
});
