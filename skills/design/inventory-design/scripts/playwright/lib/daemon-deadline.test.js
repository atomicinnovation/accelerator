import { describe, test } from 'node:test';
import assert from 'node:assert/strict';

import { COLD_START_CHECK_INTERVAL_MS, DaemonDeadline } from '../daemon-deadline.js';

const STARTED_AT_MS = 1000;

const lasting = (spentMs, { from = 20000 } = {}) => ({ beganAtMs: from, endedAtMs: from + spentMs });
const running = (spentMs, began) => ({ ...lasting(spentMs, began), running: true });
const finished = (spentMs, began) => ({ ...lasting(spentMs, began), running: false });

function deadlineWith({ deadlineMs = 6000, coldStartBoundMs = 12000 } = {}) {
  return new DaemonDeadline({ startedAtMs: STARTED_AT_MS, deadlineMs, coldStartBoundMs });
}

describe('a daemon deadline', () => {
  test('is extended by the cold starts spent, together, up to the bound', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.extensionMs([]), 0);
    assert.equal(deadline.extensionMs([running(2100)]), 2100);
    assert.equal(deadline.extensionMs([finished(2100), running(400, { from: 30000 })]), 2500);
    assert.equal(deadline.extensionMs([finished(7000), finished(7000, { from: 30000 })]), 12000);
  });

  test('is extended once by the time that cold starts spent side by side', () => {
    const deadline = deadlineWith();
    const extensionInEitherOrder = (one, other) => {
      assert.equal(deadline.extensionMs([one, other]), deadline.extensionMs([other, one]));
      return deadline.extensionMs([one, other]);
    };

    assert.equal(extensionInEitherOrder(finished(4000), finished(4000)), 4000);
    assert.equal(extensionInEitherOrder(finished(4000), running(4000, { from: 23000 })), 7000);
    assert.equal(extensionInEitherOrder(finished(4000), finished(1000, { from: 21000 })), 4000);
    assert.equal(deadline.outlastedItsBound([running(7000), running(7000)]), false);
  });

  test('is never extended without a bound', () => {
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).extensionMs([finished(2100), running(400, { from: 30000 })]), 0);
  });

  test('is not brought forward by a wall clock set back during a cold start', () => {
    const deadline = deadlineWith();

    for (const coldStart of [running(-8000), finished(-8000)]) {
      assert.equal(deadline.extensionMs([coldStart]), 0);
      assert.equal(deadline.timeLeftMs([coldStart], STARTED_AT_MS), 6000);
      assert.equal(deadline.extensionMs([finished(2100, { from: 40000 }), coldStart]), 2100);
    }
  });

  test('leaves the time until its extended end', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.timeLeftMs([], STARTED_AT_MS), 6000);
    assert.equal(deadline.timeLeftMs([], STARTED_AT_MS + 7000), -1000);
    assert.equal(deadline.timeLeftMs([running(2100)], STARTED_AT_MS + 7000), 1100);
  });

  test('is outlasted only by a cold start still running once the bound is spent', () => {
    const deadline = deadlineWith();

    assert.equal(deadline.outlastedItsBound([running(11999)]), false);
    assert.equal(deadline.outlastedItsBound([running(12000)]), true);
    assert.equal(deadline.outlastedItsBound([finished(11000), running(1000, { from: 40000 })]), true);
    assert.equal(deadline.outlastedItsBound([finished(13000)]), false);
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).outlastedItsBound([running(13000)]), false);
  });

  test('without a bound is next checked when it passes, whatever cold start is running', () => {
    const deadline = deadlineWith({ coldStartBoundMs: 0 });

    assert.equal(deadline.nextCheckInMs([], STARTED_AT_MS), 6000);
    assert.equal(deadline.nextCheckInMs([running(1500)], STARTED_AT_MS + 2000), 4000);
  });

  test('with no cold start running is next checked when it passes or a cold start could spend the bound', () => {
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS), 6000);
    assert.equal(deadlineWith({ coldStartBoundMs: 3000 }).nextCheckInMs([], STARTED_AT_MS), 3000);
    assert.equal(deadlineWith({ coldStartBoundMs: 3000 }).nextCheckInMs([finished(1000)], STARTED_AT_MS), 2000);
  });

  test('is checked often while a cold start runs, and sooner still as it passes or the bound is spent', () => {
    const deadline = deadlineWith();

    assert.equal(COLD_START_CHECK_INTERVAL_MS, 250);
    assert.equal(deadline.nextCheckInMs([running(1500)], STARTED_AT_MS + 2000), 250);
    assert.equal(deadline.nextCheckInMs([running(11900)], STARTED_AT_MS + 12100), 100);
    assert.equal(deadline.nextCheckInMs([finished(1000), running(0, { from: 30000 })], STARTED_AT_MS + 6900), 100);
  });

  test('is next checked when it passes once finished cold starts have spent the bound', () => {
    assert.equal(deadlineWith().nextCheckInMs([finished(13000)], STARTED_AT_MS + 14000), 4000);
  });

  test('is never checked again in less than a millisecond', () => {
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS + 6000), 1);
    assert.equal(deadlineWith().nextCheckInMs([], STARTED_AT_MS + 5999.5), 1);
  });

  test('describes its extension only when it has a bound', () => {
    assert.equal(deadlineWith({ coldStartBoundMs: 0 }).describe([running(2100)]), 'daemon deadline of 6000ms');
    assert.equal(
      deadlineWith().describe([running(2100)]),
      'daemon deadline of 6000ms, extended by 2100ms of cold start (bound 12000ms)'
    );
  });
});
