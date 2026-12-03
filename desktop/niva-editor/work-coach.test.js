const test = require('node:test');
const assert = require('node:assert/strict');
const { WorkClock } = require('./work-coach');

test('open but unfocused time and sleep gaps are not active work', () => {
  const clock = new WorkClock(0);
  clock.tick(10000, false);
  assert.equal(clock.activeMs, 0);
  clock.tick(1000000, true);
  assert.equal(clock.activeMs, 0);
});

test('idle time stops counting and a confirmed break is excluded', () => {
  const clock = new WorkClock(0);
  clock.tick(10000, true);
  assert.equal(clock.activeMs, 10000);
  clock.rest(10000);
  clock.activity(20000);
  clock.tick(20000, true);
  assert.equal(clock.activeMs, 10000);
  assert.equal(clock.breakUntil, 610000);
});

test('50 minutes of interaction trigger a break', () => {
  const clock = new WorkClock(0);
  let due;
  for (let now = 10000; now <= 50 * 60000; now += 10000) {
    clock.activity(now); due = clock.tick(now, true);
  }
  assert.equal(due, true);
  assert.equal(clock.activeMs, 50 * 60000);
});
