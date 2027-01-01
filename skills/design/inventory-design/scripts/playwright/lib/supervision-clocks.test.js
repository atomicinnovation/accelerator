import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { setTimeout as sleep } from 'node:timers/promises';

import { manualClock, recordingClock } from './__fixtures__/supervision-clocks.js';
import { CONTENTION_ALLOWANCE_MS, TIMER_GRANULARITY_MS } from './__fixtures__/test-timing.js';

const BY_ITS_TIME = { timeout: CONTENTION_ALLOWANCE_MS };

describe('a clock the test moves', { concurrency: true }, () => {
  test('a manual clock fires a timeout when it reaches its time, and not a millisecond before', () => {
    const clock = manualClock();
    let fired = 0;
    clock.setTimeout(() => { fired += 1; }, 6000);

    clock.advanceBy(5999);
    assert.equal(fired, 0);

    clock.advanceBy(1);
    assert.equal(fired, 1);

    clock.advanceBy(6000);
    assert.equal(fired, 1);
  });

  test('a manual clock never fires a cleared timeout', () => {
    const clock = manualClock();
    const fired = [];
    clock.clearTimeout(clock.setTimeout(() => fired.push('by clearTimeout'), 10));
    clock.clearInterval(clock.setTimeout(() => fired.push('by clearInterval'), 10));

    clock.advanceBy(10);

    assert.deepEqual(fired, []);
  });

  test('a manual clock ignores a handle it does not know', () => {
    const clock = manualClock();
    let fired = 0;
    clock.setTimeout(() => { fired += 1; }, 10);

    for (const unknown of [undefined, null, {}]) {
      clock.clearTimeout(unknown);
      clock.clearInterval(unknown);
    }
    clock.advanceBy(10);

    assert.equal(fired, 1);
  });

  test('a manual clock fires its timeouts in the order they are due, each reading its own time', () => {
    const clock = manualClock();
    const fired = [];
    const arm = (name, ms) => clock.setTimeout(() => fired.push([name, clock.monotonicNow()]), ms);
    arm('last', 30);
    arm('first', 10);
    arm('second', 20);
    arm('armed after the second', 20);

    clock.advanceBy(40);

    assert.deepEqual(fired, [['first', 10], ['second', 20], ['armed after the second', 20], ['last', 30]]);
    assert.equal(clock.monotonicNow(), 40);
  });

  test('a manual clock fires within an advance what was armed during it', () => {
    const clock = manualClock();
    const fired = [];
    clock.setTimeout(() => {
      clock.setTimeout(() => fired.push(clock.monotonicNow()), 5);
      clock.setTimeout(() => fired.push(clock.monotonicNow()), 50);
    }, 10);

    clock.advanceBy(20);

    assert.deepEqual(fired, [15]);
  });

  test('a manual clock that stands still keeps its intervals firing', BY_ITS_TIME, async () => {
    const clock = manualClock();
    const firedTwice = Promise.withResolvers();
    let fired = 0;
    const interval = clock.setInterval(() => {
      fired += 1;
      if (fired === 2) firedTwice.resolve();
    }, 5);

    await firedTwice.promise;
    clearInterval(interval);

    assert.equal(clock.monotonicNow(), 0);
  });

  test('a manual clock stops an interval cleared as a timeout', async () => {
    const clock = manualClock();
    let fired = 0;
    const interval = clock.setInterval(() => { fired += 1; }, 5);
    clock.clearTimeout(interval);

    await sleep(TIMER_GRANULARITY_MS);
    clearInterval(interval);

    assert.equal(fired, 0);
  });

  test('a manual clock that runs on fires a timeout once the time it had left has passed', BY_ITS_TIME, async () => {
    const clock = manualClock();
    const fired = Promise.withResolvers();
    clock.setTimeout(() => fired.resolve(clock.monotonicNow()), 6000);
    clock.advanceBy(5900);

    const ranOnAt = performance.now();
    clock.runOn();
    clock.runOn();
    const readingMs = await fired.promise;
    const waitedMs = performance.now() - ranOnAt;

    assert.ok(readingMs >= 6000 - TIMER_GRANULARITY_MS, `it fired at ${readingMs}`);
    assert.ok(waitedMs >= 100 - TIMER_GRANULARITY_MS, `it fired after ${waitedMs}ms`);
  });

  test('a manual clock that runs on fires what is armed meanwhile', BY_ITS_TIME, async () => {
    const clock = manualClock();
    clock.runOn();

    await new Promise(fired => clock.setTimeout(fired, 10));
  });

  test('a manual clock told to stand still again fires nothing until it is moved', async () => {
    const clock = manualClock();
    let fired = 0;
    clock.setTimeout(() => { fired += 1; }, TIMER_GRANULARITY_MS);
    clock.runOn();
    clock.standStill();
    clock.standStill();
    const stoodAtMs = clock.monotonicNow();

    await sleep(3 * TIMER_GRANULARITY_MS);
    assert.equal(fired, 0);
    assert.equal(clock.monotonicNow(), stoodAtMs);

    clock.advanceBy(TIMER_GRANULARITY_MS);
    assert.equal(fired, 1);
  });

  test('a manual clock that runs on refuses to be advanced', () => {
    const clock = manualClock();
    clock.runOn();

    assert.throws(() => clock.advanceBy(1), /runs on cannot be advanced/);
  });
});

describe('a clock that keeps what was armed on it', () => {
  test('a recording clock fires its timers, and says how each was armed and how it ended', BY_ITS_TIME, async () => {
    const clock = recordingClock();
    const intervalFired = Promise.withResolvers();
    const interval = clock.setInterval(intervalFired.resolve, 5);
    clock.clearInterval(clock.setTimeout(() => {}, 60000));
    await new Promise(fired => clock.setTimeout(fired, 10));
    await intervalFired.promise;

    assert.deepEqual(clock.timers(), [
      { kind: 'interval', delayMs: 5, ended: null },
      { kind: 'timeout', delayMs: 60000, ended: 'cleared' },
      { kind: 'timeout', delayMs: 10, ended: 'fired' },
    ]);

    clock.clearTimeout(interval);
    assert.equal(clock.timers()[0].ended, 'cleared');
  });
});
